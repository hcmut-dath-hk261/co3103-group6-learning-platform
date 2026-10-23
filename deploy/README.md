# Staging

Staging runs the latest `main` at **http://dath261-group6.indonesiacentral.cloudapp.azure.com** for the team, the lecturer and the interim demo. It uses the same `docker-compose.yml` as every member's machine, plus [`staging/docker-compose.override.yml`](staging/docker-compose.override.yml). The lead owns it (issue [#13](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/13)).

| Item | Value |
|---|---|
| Host | Azure for Students virtual machine `vm-staging`, Ubuntu 24.04, `Standard_B2ats_v2` (2 vCPU, 1 GB RAM plus a 2 GB swap file) |
| Region | `indonesiacentral`, zone 2, in resource group `rg-dath261-group6-staging` |
| Address | Static public IP `70.153.138.144` with the DNS label `dath261-group6` |
| Open ports | 80 from the Internet; 22 only from the lead's IP. The override also stops PostgreSQL and the API from publishing 5432 and 8000 on the machine itself |
| App directory | `/home/dath/app`, owned by user `dath`; `DEPLOYED_REV` in it holds the running commit, `/home/dath/app.old` holds the previous one |
| Secrets | `/home/dath/app/.env`, mode 600, generated on the machine. Never copied into the repository |
| Deploy log | `/home/dath/deploy.log` |

## Deploy a new commit

Run this from the repository root on a machine where `az login` reaches the team subscription:

```bash
bash deploy/staging/deploy.sh
```

Without an argument it deploys the latest `origin/main`. Pass a commit to deploy that one instead, for example the value of `DEPLOYED_REV` in `app.old` to go back one version. Going back does not undo database migrations, so a rollback across a new migration needs an `alembic downgrade` by hand first.

The script sends the code through `az vm run-command` rather than SSH. The organization disables deploy keys, so the machine cannot pull from GitHub, and port 22 accepts a single IP while the lead's home network changes IP often. It packs the commit with `git archive`, uploads it in parts of about 33 KB (run-command silently drops scripts near 200 KB), and checks the SHA-256 on arrival. On the machine it builds the images in a new directory first, so a failed build leaves the running version untouched. Then it swaps the directories, starts the containers, waits for `/api/health`, runs the seed, and finally checks the health endpoint again from outside. A full run takes about six minutes, most of it the image build on 1 GB of memory.

The seed runs on every deploy because it never creates duplicates; see [backend/docs/seed.md](../backend/docs/seed.md).

## Trial account passwords

The three `SEED_*_PASSWORD` values live only in the `.env` on the machine. To read them and pass them to the team outside the repository:

```bash
az vm run-command invoke -g rg-dath261-group6-staging -n vm-staging --command-id RunShellScript \
  --scripts 'grep ^SEED_ /home/dath/app/.env' --query 'value[0].message' -o tsv
```

## Logs and a shell

Container logs, without SSH:

```bash
az vm run-command invoke -g rg-dath261-group6-staging -n vm-staging --command-id RunShellScript \
  --scripts 'cd /home/dath/app && runuser -u dath -- docker compose logs --tail 100 backend' \
  --query 'value[0].message' -o tsv
```

For an interactive shell, first let your current IP through the firewall, then connect with the key created for this machine:

```bash
az network nsg rule update -g rg-dath261-group6-staging --nsg-name vm-stagingNSG -n allow-ssh-admin \
  --source-address-prefixes "$(curl -s https://api.ipify.org)/32"
ssh -i ~/.ssh/dath261_staging dath@dath261-group6.indonesiacentral.cloudapp.azure.com
```

Some networks send SSH out through a different IP than the one `api.ipify.org` reports, in which case SSH still times out. Run-command does not depend on it.

## Rebuild from nothing

These steps recreate staging in an empty subscription. They need the Azure CLI and an SSH key pair at `~/.ssh/dath261_staging`.

The subscription policy allows only `indonesiacentral`, `eastasia`, `uaenorth`, `centralindia` and `indiasouthcentral`. In `indonesiacentral` the B series sizes are offered to this subscription in zone 2 only, which is why the commands pin the zone.

### 1. Create the machine

```bash
az group create -n rg-dath261-group6-staging -l indonesiacentral
az vm create -g rg-dath261-group6-staging -n vm-staging -l indonesiacentral --zone 2 \
  --image Ubuntu2404 --size Standard_B2ats_v2 --storage-sku StandardSSD_LRS \
  --admin-username dath --ssh-key-values ~/.ssh/dath261_staging.pub \
  --public-ip-sku Standard --public-ip-address-allocation static \
  --public-ip-address-dns-name dath261-group6 --nsg-rule NONE
```

### 2. Open port 80, and port 22 for your IP only

```bash
az network nsg rule create -g rg-dath261-group6-staging --nsg-name vm-stagingNSG -n allow-http \
  --priority 1010 --protocol Tcp --destination-port-ranges 80 \
  --source-address-prefixes Internet --access Allow
az network nsg rule create -g rg-dath261-group6-staging --nsg-name vm-stagingNSG -n allow-ssh-admin \
  --priority 1000 --protocol Tcp --destination-port-ranges 22 \
  --source-address-prefixes "$(curl -s https://api.ipify.org)/32" --access Allow
```

### 3. Install Docker, add swap, and generate the secrets

The quoted script runs on the machine, so every `openssl rand` value is generated there and never printed.

```bash
az vm run-command invoke -g rg-dath261-group6-staging -n vm-staging --command-id RunShellScript \
  --query 'value[0].message' -o tsv --scripts '
set -eu
apt-get update -q && apt-get install -yq docker.io docker-compose-v2
usermod -aG docker dath
fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo "/swapfile none swap sw 0 0" >> /etc/fstab
mkdir -p /home/dath/app && cd /home/dath/app && umask 077
cat > .env <<EOF
POSTGRES_USER=app
POSTGRES_PASSWORD=$(openssl rand -hex 24)
POSTGRES_DB=app
JWT_SECRET=$(openssl rand -hex 32)
SEED_LEARNER_PASSWORD=$(openssl rand -hex 12)
SEED_INSTRUCTOR_PASSWORD=$(openssl rand -hex 12)
SEED_ADMIN_PASSWORD=$(openssl rand -hex 12)
EOF
chown -R dath:dath /home/dath/app'
```

`DEV_AUTH` is left out on purpose: staging must refuse the temporary `dev-<user_id>` tokens.

### 4. Deploy and check

```bash
bash deploy/staging/deploy.sh
curl http://dath261-group6.indonesiacentral.cloudapp.azure.com/api/health
```

The health call answers `{"status":"ok","database":"ok"}`. Record the URL in the Project Information tab of the weekly progress Google Doc if it changed.

## Cost and limits

| Item | Note |
|---|---|
| Cost | About 14 USD a month against the 100 USD student credit |
| Memory | 1 GB is enough for the current build with the swap file. The planned upgrade is `Standard_B2als_v2` (4 GB), due with HTTPS by Sunday 08/11 in the checkpoints of the main README; `B1ms` is not offered in this region |
| HTTPS | Not yet, plain HTTP only |
| Quota | 6 regional vCPUs for the subscription |
