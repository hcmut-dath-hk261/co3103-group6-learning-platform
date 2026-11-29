import { useState, useRef } from 'react';
import { courseService, type FileMaterial } from '../../services/courseService';

interface FileMaterialUploaderProps {
  lessonId: number | string;
  existingMaterial?: FileMaterial | null;
  defaultPosition?: number;
  onUploadSuccess: () => void;
}

export function FileMaterialUploader({
  lessonId,
  existingMaterial,
  defaultPosition = 1,
  onUploadSuccess,
}: FileMaterialUploaderProps) {
  const [fileTitle, setFileTitle] = useState(existingMaterial?.title || '');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleUpload = async () => {
    setErrorMessage(null);
    setSuccessMessage(null);

    if (!selectedFile) {
      setErrorMessage('Please select a file to upload.');
      return;
    }

    const ext = selectedFile.name.split('.').pop()?.toLowerCase();
    if (ext === 'html' || ext === 'svg') {
      setErrorMessage('Formats .html and .svg are prohibited for security reasons.');
      return;
    }

    if (selectedFile.size > 20 * 1024 * 1024) {
      setErrorMessage('File size exceeds the 20MB limit.');
      return;
    }

    setLoading(true);
    try {
      await courseService.uploadFileMaterial(
        lessonId,
        selectedFile,
        fileTitle.trim() || selectedFile.name,
        existingMaterial?.id,
        defaultPosition
      );

      setSuccessMessage(
        existingMaterial
          ? 'File material updated successfully.'
          : 'File material uploaded successfully.'
      );
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = '';
      onUploadSuccess();
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to upload file material.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ background: '#f8fafc', padding: 16, borderRadius: 6, border: '1px solid #e2e8f0', marginTop: 12 }}>
      <strong style={{ display: 'block', marginBottom: 10, color: '#1e293b' }}>
        📎 File Material / Slide / PDF
      </strong>

      {errorMessage && (
        <div
          role="alert"
          style={{ background: '#fee2e2', border: '1px solid #ef4444', color: '#b91c1c', padding: 8, borderRadius: 4, marginBottom: 10, fontSize: '0.85rem' }}
        >
          ⚠️ {errorMessage}
        </div>
      )}

      {successMessage && (
        <div
          role="status"
          style={{ background: '#dcfce7', border: '1px solid #22c55e', color: '#15803d', padding: 8, borderRadius: 4, marginBottom: 10, fontSize: '0.85rem' }}
        >
          ✓ {successMessage}
        </div>
      )}

      {existingMaterial && (
        <div style={{ marginBottom: 10, fontSize: '0.9rem', color: '#0369a1' }}>
          📄 Current file: <strong>{existingMaterial.title}</strong>
        </div>
      )}

      <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <input
          type="text"
          placeholder="Display title for file..."
          aria-label="File display title"
          value={fileTitle}
          onChange={(e) => setFileTitle(e.target.value)}
          style={{ padding: '8px 10px', border: '1px solid #cbd5e1', borderRadius: 4 }}
        />
        <input
          ref={fileInputRef}
          type="file"
          aria-label="Select file to upload"
          onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
          style={{ fontSize: '0.85rem' }}
        />
        <button
          type="button"
          onClick={handleUpload}
          disabled={loading}
          style={{
            alignSelf: 'flex-start',
            background: '#2563eb',
            color: '#fff',
            border: 'none',
            padding: '8px 14px',
            borderRadius: 4,
            cursor: loading ? 'not-allowed' : 'pointer',
            fontSize: '0.85rem',
            fontWeight: 500,
          }}
        >
          {loading ? 'Uploading...' : existingMaterial ? 'Replace File' : 'Upload File'}
        </button>
      </div>
    </div>
  );
}