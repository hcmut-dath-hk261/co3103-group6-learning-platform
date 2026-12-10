import React from 'react';
import styles from './FormInput.module.css';

export interface FormInputProps {
  label: string;
  name: string;
  type?: 'text' | 'email' | 'password' | 'number' | 'select' | 'textarea' | 'datetime-local';
  value: string | number;
  onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => void;
  placeholder?: string;
  required?: boolean;
  error?: string;
  options?: Array<{ value: string | number; label: string }>;
  maxLength?: number;
  min?: number;
  max?: number;
  helperText?: string;
}

const FormInput: React.FC<FormInputProps> = ({
  label,
  name,
  type = 'text',
  value,
  onChange,
  placeholder,
  required = false,
  error,
  options,
  maxLength,
  min,
  max,
  helperText,
}) => {
  const inputId = `input-${name}`;

  if (type === 'select') {
    return (
      <div className={styles.field}>
        <label htmlFor={inputId} className={styles.label}>
          {label}
          {required && <span className={styles.required}> *</span>}
        </label>
        <select
          id={inputId}
          name={name}
          value={value}
          onChange={onChange}
          className={`${styles.input} ${error ? styles.error : ''}`}
          aria-invalid={!!error}
          aria-describedby={error ? `${inputId}-error` : helperText ? `${inputId}-helper` : undefined}
          required={required}
        >
          <option value="">{placeholder ?? 'Select…'}</option>
          {options?.map((opt) => (
            <option key={String(opt.value)} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
        {error && <span id={`${inputId}-error`} className={styles.errorText} role="alert">{error}</span>}
        {helperText && !error && <span id={`${inputId}-helper`} className={styles.helperText}>{helperText}</span>}
      </div>
    );
  }

  if (type === 'textarea') {
    return (
      <div className={styles.field}>
        <label htmlFor={inputId} className={styles.label}>
          {label}
          {required && <span className={styles.required}> *</span>}
        </label>
        <textarea
          id={inputId}
          name={name}
          value={value}
          onChange={onChange}
          placeholder={placeholder}
          className={`${styles.textarea} ${error ? styles.error : ''}`}
          aria-invalid={!!error}
          aria-describedby={error ? `${inputId}-error` : helperText ? `${inputId}-helper` : undefined}
          required={required}
          maxLength={maxLength}
        />
        {error && <span id={`${inputId}-error`} className={styles.errorText} role="alert">{error}</span>}
        {helperText && !error && <span id={`${inputId}-helper`} className={styles.helperText}>{helperText}</span>}
      </div>
    );
  }

  return (
    <div className={styles.field}>
      <label htmlFor={inputId} className={styles.label}>
        {label}
        {required && <span className={styles.required}> *</span>}
      </label>
      <input
        id={inputId}
        type={type}
        name={name}
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        className={`${styles.input} ${error ? styles.error : ''}`}
        aria-invalid={!!error}
        aria-describedby={error ? `${inputId}-error` : helperText ? `${inputId}-helper` : undefined}
        required={required}
        maxLength={maxLength}
        min={min}
        max={max}
      />
      {error && <span id={`${inputId}-error`} className={styles.errorText} role="alert">{error}</span>}
      {helperText && !error && <span id={`${inputId}-helper`} className={styles.helperText}>{helperText}</span>}
    </div>
  );
};

export default FormInput;