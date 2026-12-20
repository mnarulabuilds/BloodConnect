export interface FieldValidationResult {
  valid: boolean;
  message?: string;
}

export function validateEmail(email: string): FieldValidationResult {
  if (!email.trim()) {
    return { valid: false, message: 'Email address is required' };
  }
  if (!/^[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+$/.test(email.trim())) {
    return { valid: false, message: 'Please enter a valid email' };
  }
  return { valid: true };
}

export function validateRequired(value: string, label: string): FieldValidationResult {
  if (!value.trim()) {
    return { valid: false, message: `${label} is required` };
  }
  return { valid: true };
}

export function validatePassword(password: string): FieldValidationResult {
  if (!password) {
    return { valid: false, message: 'Password is required' };
  }
  if (password.length < 8) {
    return { valid: false, message: 'Password must be at least 8 characters' };
  }
  if (password.length > 72) {
    return { valid: false, message: 'Password must be at most 72 characters' };
  }
  if (!/[A-Z]/.test(password)) {
    return { valid: false, message: 'Password must contain at least one uppercase letter' };
  }
  if (!/[0-9]/.test(password)) {
    return { valid: false, message: 'Password must contain at least one number' };
  }
  return { valid: true };
}

export function validatePhone(phone: string): FieldValidationResult {
  if (!phone.trim()) {
    return { valid: false, message: 'Phone number is required' };
  }
  if (!/^\+?[0-9]{10,15}$/.test(phone.trim())) {
    return { valid: false, message: 'Phone must be 10-15 digits' };
  }
  return { valid: true };
}

const ALLOWED_AVATAR_DATA_URL = /^data:image\/(jpeg|jpg|png|gif|webp);base64,[A-Za-z0-9+/=\s]+$/i;

export function isAllowedAvatarDataUrl(value: string): boolean {
  const trimmed = value.trim();
  if (!trimmed) return true;
  const lowered = trimmed.toLowerCase();
  if (lowered.includes('svg') || lowered.includes('script') || lowered.startsWith('data:text/') || lowered.includes('javascript:')) {
    return false;
  }
  return ALLOWED_AVATAR_DATA_URL.test(trimmed);
}

export function validateLoginForm(email: string, password: string) {
  const emailResult = validateEmail(email);
  const passwordResult = validateRequired(password, 'Password');
  return {
    emailError: emailResult.valid ? '' : emailResult.message ?? '',
    passwordError: passwordResult.valid ? '' : passwordResult.message ?? '',
    isValid: emailResult.valid && passwordResult.valid,
  };
}
