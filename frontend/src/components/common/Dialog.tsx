import React, { useEffect, useId, useRef } from 'react';
import { X } from 'lucide-react';

interface DialogProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  size?: 'narrow' | 'default' | 'wide';
  footer?: React.ReactNode;
  children: React.ReactNode;
}

/**
 * Accessible native HTML <dialog> modal using showModal() with Escape and backdrop dismiss.
 */
export const Dialog: React.FC<DialogProps> = ({
  open,
  onClose,
  title,
  subtitle,
  size = 'default',
  footer,
  children,
}) => {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const titleId = useId();

  useEffect(() => {
    const el = dialogRef.current;
    if (!el) return;

    if (open) {
      if (!el.open) {
        if (typeof el.showModal === 'function') {
          el.showModal();
        } else {
          el.setAttribute('open', '');
        }
      }
    } else if (el.open) {
      if (typeof el.close === 'function') {
        el.close();
      } else {
        el.removeAttribute('open');
      }
    }
  }, [open]);

  if (!open) return null;

  return (
    <dialog
      ref={dialogRef}
      className={`mgx-dialog${size !== 'default' ? ` ${size}` : ''}`}
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current) {
          onClose();
        }
      }}
    >
      <div className="mgx-dialog-inner">
        <div className="mgx-dialog-header">
          <div>
            <h2 id={titleId} className="mgx-dialog-title">
              {title}
            </h2>
            {subtitle && <p className="page-subtitle">{subtitle}</p>}
          </div>
          <button
            type="button"
            className="btn btn-sm"
            onClick={onClose}
            aria-label="Close dialog"
          >
            <X size={16} aria-hidden="true" />
            Close
          </button>
        </div>
        <div className="mgx-dialog-body">{children}</div>
        {footer && <div className="mgx-dialog-footer">{footer}</div>}
      </div>
    </dialog>
  );
};
