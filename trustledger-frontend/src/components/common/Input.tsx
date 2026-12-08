import { forwardRef, useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react';

interface FieldProps {
  label: string;
  error?: string;
  hint?: string;
  required?: boolean;
  leading?: ReactNode;
  trailing?: ReactNode;
  wrapperClassName?: string;
}

function Shell({
  id, label, error, hint, required, leading, trailing, wrapperClassName, children,
}: FieldProps & { id: string; children: ReactNode }) {
  return (
    <div className={`field ${wrapperClassName ?? ''}`}>
      <label htmlFor={id}>
        {label}
        {required && <span className="req" aria-hidden>*</span>}
      </label>
      <div className={`control ${error ? 'invalid' : ''}`}>
        {leading && <span className="lead">{leading}</span>}
        {children}
        {trailing && <span className="trail">{trailing}</span>}
      </div>
      {error ? <span className="error" id={`${id}-err`} role="alert">{error}</span> : hint ? <span className="hint">{hint}</span> : null}
    </div>
  );
}

export const Input = forwardRef<HTMLInputElement, FieldProps & Omit<InputHTMLAttributes<HTMLInputElement>, 'required'>>(
  ({ label, error, hint, required, leading, trailing, wrapperClassName, id, ...rest }, ref) => {
    const auto = useId();
    const fid = id ?? auto;
    return (
      <Shell {...{ id: fid, label, error, hint, required, leading, trailing, wrapperClassName }}>
        <input ref={ref} id={fid} aria-invalid={!!error} aria-describedby={error ? `${fid}-err` : undefined} required={required} {...rest} />
      </Shell>
    );
  },
);
Input.displayName = 'Input';

export const TextArea = forwardRef<HTMLTextAreaElement, FieldProps & Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, 'required'>>(
  ({ label, error, hint, required, wrapperClassName, id, ...rest }, ref) => {
    const auto = useId();
    const fid = id ?? auto;
    return (
      <Shell {...{ id: fid, label, error, hint, required, wrapperClassName }}>
        <textarea ref={ref} id={fid} aria-invalid={!!error} required={required} {...rest} />
      </Shell>
    );
  },
);
TextArea.displayName = 'TextArea';

export const Select = forwardRef<HTMLSelectElement, FieldProps & Omit<SelectHTMLAttributes<HTMLSelectElement>, 'required'>>(
  ({ label, error, hint, required, leading, wrapperClassName, id, children, ...rest }, ref) => {
    const auto = useId();
    const fid = id ?? auto;
    return (
      <Shell {...{ id: fid, label, error, hint, required, leading, wrapperClassName }}>
        <select ref={ref} id={fid} aria-invalid={!!error} required={required} {...rest}>
          {children}
        </select>
      </Shell>
    );
  },
);
Select.displayName = 'Select';
