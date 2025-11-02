/**
 * AttachmentViewer Component
 * 
 * Code Interpreterが生成した画像やファイルを表示するコンポーネント
 */

import React from 'react';
import { Attachment } from '../models/agentMessage';
import '../styles/AttachmentViewer.css';

interface AttachmentViewerProps {
    attachments: Attachment[];
}

/**
 * 添付ファイルを表示するコンポーネント
 */
export const AttachmentViewer: React.FC<AttachmentViewerProps> = ({ attachments }) => {
    console.log('[AttachmentViewer] Received attachments:', attachments);
    
    if (!attachments || attachments.length === 0) {
        console.log('[AttachmentViewer] No attachments to display');
        return null;
    }
    
    console.log('[AttachmentViewer] Rendering', attachments.length, 'attachments');

    const handleDownload = (attachment: Attachment) => {
        try {
            // Base64をBlobに変換
            const byteCharacters = atob(attachment.content_base64);
            const byteNumbers = new Array(byteCharacters.length);
            for (let i = 0; i < byteCharacters.length; i++) {
                byteNumbers[i] = byteCharacters.charCodeAt(i);
            }
            const byteArray = new Uint8Array(byteNumbers);
            const blob = new Blob([byteArray], { type: attachment.content_type });

            // ダウンロード用のリンクを作成
            const url = window.URL.createObjectURL(blob);
            const link = document.createElement('a');
            link.href = url;
            link.download = attachment.filename;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            window.URL.revokeObjectURL(url);
        } catch (error) {
            console.error('Failed to download attachment:', error);
        }
    };

    return (
        <div className="attachment-viewer">
            <div className="attachment-header">
                <span className="attachment-icon">📎</span>
                <span className="attachment-title">
                    生成されたファイル ({attachments.length}件)
                </span>
            </div>
            <div className="attachment-grid">
                {attachments.map((attachment, index) => (
                    <div key={`${attachment.file_id}-${index}`} className="attachment-item">
                        {attachment.content_type.startsWith('image/') ? (
                            <div className="image-container">
                                <img
                                    src={`data:${attachment.content_type};base64,${attachment.content_base64}`}
                                    alt={attachment.filename}
                                    className="attachment-image"
                                    loading="lazy"
                                />
                                <div className="image-overlay">
                                    <button
                                        className="download-button"
                                        onClick={() => handleDownload(attachment)}
                                        title="ダウンロード"
                                    >
                                        <span className="download-icon">⬇️</span>
                                        ダウンロード
                                    </button>
                                </div>
                            </div>
                        ) : (
                            <div className="file-container">
                                <div className="file-icon">📄</div>
                                <div className="file-info">
                                    <div className="file-name">{attachment.filename}</div>
                                    <button
                                        className="download-button-small"
                                        onClick={() => handleDownload(attachment)}
                                    >
                                        ダウンロード
                                    </button>
                                </div>
                            </div>
                        )}
                        <div className="attachment-filename">{attachment.filename}</div>
                    </div>
                ))}
            </div>
        </div>
    );
};

export default AttachmentViewer;
