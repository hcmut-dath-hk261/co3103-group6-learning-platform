# Staging

Staging runs the latest `main` at **https://dath261-group6.indonesiacentral.cloudapp.azure.com** for the team, the lecturer and the demos. It uses the same `docker-compose.yml` as every member's machine, plus [`staging/docker-compose.override.yml`](staging/docker-compose.override.yml), which puts [`staging/nginx-https.conf`](staging/nginx-https.conf) in place of the frontend's own nginx configuration. The lead owns it (issues [#13](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/13) and [#63](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/63)).

| Item | Value |
|---|---|
| Host | Azure for Students virtual machine `vm-staging`, Ubuntu 24.04, `Standard_B2als_v2` (2 vCPU, 4 GB RAM plus a 2 GB swap file) |
| Region | `indonesiacentral`, zone 2, in resource group `rg-dath261-group6-staging` |
| Address | Static public IP `70.153.138.144` with the DNS label `dath261-group6` |
| Open ports | 443 and 80 from the Internet, where 80 only redirects to HTTPS; 22 only from the lead's IP. The override also stops PostgreSQL and the API from publishing 5432 and 8000 on the machine itself |
| Certificate | Let's Encrypt, managed by `certbot` on the machine under `/etc/letsencrypt` and mounted read only into the frontend container. See [HTTPS certificate](#https-certificate) |
| App directory | `/home/dath/app`, owned by user `dath`; `DEPLOYED_REV` in it holds the running commit, `/home/dath/app.old` holds the previous one |
| Secrets | `/home/dath/app/.env`, mode 600, generated on the machine. Never copied into the repository |
| Deploy log | `/home/dath/deploy.log` |
| Backups | Daily database dump and archive of uploaded files at 03:17 Vietnam time in `/home/dath/backups`, kept 14 days. See [Database and file backup](#database-and-file-backup) |

## Deploy a new commit

Run this from the repository root on a machine where `az login` reaches the team subscription:

```bash
bash deploy/staging/deploy.sh
```

Without an argument it deploys the latest `origin/main`. Pass a commit to deploy that one instead, for example the value of `DEPLOYED_REV` in `app.old` to go back one version. Going back does not undo database migrations, so a rollback across a new migration needs an `alembic downgrade` by hand first.

The script sends the code through `az vm run-command` rather than SSH. The organization disables deploy keys, so the machine cannot pull from GitHub, and port 22 accepts a single IP while the lead's home network changes IP often. It packs the commit with `git archive`, uploads it in parts of about 33 KB (run-command silently drops scripts near 200 KB), and checks the SHA-256 on arrival. On the machine it builds the images in a new directory first, so a failed build leaves the running version untouched. Then it swaps the directories, starts the containers, waits for `/api/health` over HTTPS on the machine itself, runs the seed, and finally checks the health endpoint again from outside. A full run takes several minutes, most of it the image build.

The override and `nginx-https.conf` are taken from the checkout that runs the script, not from the commit being deployed, so going back to an older commit keeps HTTPS. The script stops before touching the running version if the machine has no certificate yet.

## HTTPS certificate

The certificate comes from Let's Encrypt for the Azure DNS name. Get it once, before the first deploy that serves HTTPS:

```bash
bash deploy/staging/enable-https.sh
```

The script opens port 443 in the network security group, installs `certbot` on the machine and requests the certificate in standalone mode: `certbot` stops the frontend container, answers the challenge on port 80 itself, then starts the container again. It then runs a renewal dry run the same way. Each of the two steps takes staging offline for about half a minute. Running the script again once the certificate exists only prints its expiry date.

Renewal is automatic. The `certbot.timer` installed with the package tries twice a day and renews when fewer than 30 days remain, with the same stop and start hooks, so a renewal also costs about half a minute offline. The new certificate is in use as soon as the container starts again. To check the expiry date:

```bash
az vm run-command invoke -g rg-dath261-group6-staging -n vm-staging --command-id RunShellScript \
  --scripts 'certbot certificates' --query 'value[0].message' -o tsv
```

The DNS name `cloudapp.azure.com` is not on the public suffix list, so Let's Encrypt counts it under `azure.com` for its rate limits. If a request is refused for that reason, nothing on staging changes; wait and run the script again.

## Resize the machine

The machine moved from `Standard_B2ats_v2` (1 GB) to `Standard_B2als_v2` (4 GB) for #63. Resizing restarts the machine, and the containers come back by themselves through `restart: unless-stopped`. First check that the size is offered on the current host:

```bash
az vm list-vm-resize-options -g rg-dath261-group6-staging -n vm-staging \
  --query "[?name=='Standard_B2als_v2'].name" -o tsv
```

If it prints the size, resize in place:

```bash
az vm resize -g rg-dath261-group6-staging -n vm-staging --size Standard_B2als_v2
```

If it prints nothing, deallocate first, then resize and start. The static IP and the DNS name stay the same:

```bash
az vm deallocate -g rg-dath261-group6-staging -n vm-staging
az vm resize -g rg-dath261-group6-staging -n vm-staging --size Standard_B2als_v2
az vm start -g rg-dath261-group6-staging -n vm-staging
```

The seed runs on every deploy because it never creates duplicates; see [backend/docs/seed.md](../backend/docs/seed.md).

## Database and file backup

A systemd timer on the machine backs up staging every day at 03:17 Vietnam time into `/home/dath/backups`. Each run writes a pair with the same timestamp: `app-YYYYMMDD-HHMMSS.dump`, a `pg_dump` custom format file, and `files-YYYYMMDD-HHMMSS.tar.gz`, an archive of the `files` volume that holds uploads from the storage module of [#64](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/64). Files older than 14 days are deleted. The database is dumped first and the uploads archived second. The backend writes a file before it commits the row that points to it, so an upload during the backup never leaves the dump pointing at a missing file; only a file replaced or deleted in the few seconds between the two steps can be missing from the archive. Install it once, and again whenever [`staging/db-backup.sh`](staging/db-backup.sh) changes:

```bash
bash deploy/staging/enable-backup.sh
```

The script copies `db-backup.sh` to `/usr/local/bin/db-backup` on the machine, installs `db-backup.service` and `db-backup.timer`, takes one backup straight away and restores it into a scratch database to prove the file works. It prints `BACKUP_OK` only when the restored copy has the same tables and the same number of rows in every table as the live database, and the archive of uploads reads in full and holds as many files as the live volume. Staging stays online throughout. The timer has `Persistent=true`, so a run missed while the machine was off happens as soon as it starts again. `pg_dump` and `pg_restore` run inside the `db` container, so they always match the server version and need no password. The uploads are read and written through a throwaway container of the backend image (`docker compose run --rm --no-deps backend`), which works even while the backend is stopped.

To list the backups and the last runs:

```bash
az vm run-command invoke -g rg-dath261-group6-staging -n vm-staging --command-id RunShellScript \
  --scripts 'ls -lh /home/dath/backups; journalctl -u db-backup.service -n 6 --no-pager -o cat' \
  --query 'value[0].message' -o tsv
```

To test a backup without touching live data, restore it into the scratch database and compare row counts, then compare the number of files in its archive with the live volume. Without a file name it takes the newest backup. It ends with `RESTORE_CHECK_OK` when every table and the file count match; an older backup shows what changed since it was taken, which is expected. A dump made before uploads were backed up has no archive, so `check` stops after the database part and says so.

```bash
az vm run-command invoke -g rg-dath261-group6-staging -n vm-staging --command-id RunShellScript \
  --scripts 'db-backup check /home/dath/backups/app-20261108-031700.dump' \
  --query 'value[0].message' -o tsv
```

To restore for real, which replaces the live database and the uploaded files:

```bash
az vm run-command invoke -g rg-dath261-group6-staging -n vm-staging --command-id RunShellScript \
  --scripts 'db-backup restore /home/dath/backups/app-20261108-031700.dump' \
  --query 'value[0].message' -o tsv
```

It first refuses an archive that does not read in full, then backs up the live database and uploads, so a restore can itself be undone with the file it names; if the restore fails halfway, it prints the command that goes back to that file. Then it stops the backend, drops and recreates the database, restores the dump, empties the `files` volume and unpacks the matching archive into it, starts the backend again, and ends with `RESTORE_OK`. Given an older dump without an archive, it restores the database only and leaves the uploads as they are. The API is down only while the restore runs, a few seconds at the current size. When the file predates a migration of the running code, the backend applies that migration again as it starts, because its container runs `alembic upgrade head` first.

The backups sit on the machine's own disk. They cover a bad migration, a faulty deploy or deleted rows, not the loss of the machine or its disk. Before a risky change to the machine itself, copy the backups off it over SSH (see [Logs and a shell](#logs-and-a-shell)):

```bash
scp -i ~/.ssh/dath261_staging \
  "dath@dath261-group6.indonesiacentral.cloudapp.azure.com:/home/dath/backups/app-*.dump" \
  "dath@dath261-group6.indonesiacentral.cloudapp.azure.com:/home/dath/backups/files-*.tar.gz" .
```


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
  --image Ubuntu2404 --size Standard_B2als_v2 --storage-sku StandardSSD_LRS \
  --admin-username dath --ssh-key-values ~/.ssh/dath261_staging.pub \
  --public-ip-sku Standard --public-ip-address-allocation static \
  --public-ip-address-dns-name dath261-group6 --nsg-rule NONE
```

### 2. Open port 80, and port 22 for your IP only

Port 443 is opened later by `enable-https.sh`.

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

### 4. Get the certificate, deploy, turn on backups and check

On a new machine there is no frontend container yet for `enable-https.sh` to stop; its stop and start hooks ignore that, and `certbot` finds port 80 free. `enable-backup.sh` needs the running `db` container, so it comes after the first deploy.

```bash
bash deploy/staging/enable-https.sh
bash deploy/staging/deploy.sh
bash deploy/staging/enable-backup.sh
curl https://dath261-group6.indonesiacentral.cloudapp.azure.com/api/health
```

The health call answers `{"status":"ok","database":"ok"}`. Record the URL in the Project Information tab of the weekly progress Google Doc if it changed.

## Cost and limits

| Item | Note |
|---|---|
| Cost | About 37 USD a month against the 100 USD student credit: `Standard_B2als_v2` is 0.0428 USD an hour in `indonesiacentral` (about 31 USD a month), the rest is the disk and the IP. The 1 GB size cost about 14 USD a month in all |
| Memory | 4 GB since #63, so image builds and a pilot with many learners do not depend on swap; `B1ms` is not offered in this region |
| HTTPS | Let's Encrypt certificate, renewed automatically; see [HTTPS certificate](#https-certificate) |
| Quota | 6 regional vCPUs for the subscription |
