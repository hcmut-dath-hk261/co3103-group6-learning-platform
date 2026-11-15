import { useState } from 'react';
import { courseService, type FileMaterial } from '../../services/courseService';

interface FileMaterialUploaderProps {
  lessonId: number | string;
  existingMaterial?: FileMaterial | null;
  onUploadSuccess: () => void;
}

export function FileMaterialUploader({ lessonId, existingMaterial, onUploadSuccess }: FileMaterialUploaderProps) {
  const [fileTitle, setFileTitle] = useState(existingMaterial?.title || '');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleUpload = async () => {
    setErrorMessage(null);
    if (!selectedFile && !existingMaterial) {
      setErrorMessage('Vui lòng chọn một file đính kèm.');
      return;
    }

    if (selectedFile) {
      // Quy chuẩn #70: Chặn các file nguy hiểm
      const ext = selectedFile.name.split('.').pop()?.toLowerCase();
      if (ext === 'html' || ext === 'svg') {
        setErrorMessage('Định dạng .html và .svg bị cấm để đảm bảo bảo mật.');
        return;
      }
      // Giới hạn 20MB
      if (selectedFile.size > 20 * 1024 * 1024) {
        setErrorMessage('File vượt quá giới hạn 20MB.');
        return;
      }
    }

    setLoading(true);
    try {
      await courseService.uploadFileMaterial(
        lessonId,
        selectedFile as File,
        fileTitle || (selectedFile ? selectedFile.name : 'Tài liệu đính kèm'),
        existingMaterial?.id
      );
      alert(existingMaterial ? 'Đã cập nhật file mới!' : 'Đã tải lên học liệu file thành công!');
      setSelectedFile(null);
      onUploadSuccess();
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi upload tài liệu');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ background: '#f8fafc', padding: 14, borderRadius: 6, border: '1px solid #e2e8f0', marginTop: 10 }}>
      <strong style={{ display: 'block', marginBottom: 8, color: '#1e293b' }}>📎 Học liệu dạng File / Slide / PDF (#64, #70)</strong>

      {/* Banner báo lỗi server */}
      {errorMessage && (
        <div style={{ background: '#fee2e2', border: '1px solid #ef4444', color: '#b91c1c', padding: 8, borderRadius: 4, marginBottom: 10, fontSize: '0.85rem' }}>
          ⚠️ {errorMessage}
        </div>
      )}

      {existingMaterial && (
        <div style={{ marginBottom: 10, fontSize: '0.9rem', color: '#0369a1' }}>
          📄 Đã có file: <strong>{existingMaterial.title}</strong>
          {existingMaterial.file_url && (
            <a href={existingMaterial.file_url} target="_blank" rel="noreferrer" style={{ marginLeft: 10, textDecoration: 'underline' }}>
              Tải về xem
            </a>
          )}
        </div>
      )}

      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        <input
          type="text"
          placeholder="Tiêu đề hiển thị file..."
          value={fileTitle}
          onChange={(e) => setFileTitle(e.target.value)}
          style={{ padding: '6px 10px', border: '1px solid #cbd5e1', borderRadius: 4 }}
        />
        <input
          type="file"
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
            padding: '6px 14px',
            borderRadius: 4,
            cursor: 'pointer',
            fontSize: '0.85rem',
          }}
        >
          {loading ? 'Đang tải lên...' : existingMaterial ? 'Thay thế file này' : 'Lưu học liệu file'}
        </button>
      </div>
    </div>
  );
}