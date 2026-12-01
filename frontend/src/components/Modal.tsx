import { useEffect, useId, useRef, type ReactNode } from 'react';
import Icon from './Icon';

type Props = { title: string; onClose: () => void; children: ReactNode };

export default function Modal({ title, onClose, children }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const heading = useId();

  useEffect(() => {
    // Unmounting removes the element, which closes it. Calling close() here would fire `onClose`.
    const element = dialog.current;
    if (element && !element.open) element.showModal();
  }, []);

  return (
    <dialog ref={dialog} className="modal" aria-labelledby={heading} onClose={onClose}>
      <header className="modal-header">
        <h2 id={heading}>{title}</h2>
        <button className="icon-button" aria-label="关闭" onClick={onClose}>
          <Icon name="close" />
        </button>
      </header>
      <div className="modal-body">{children}</div>
    </dialog>
  );
}
