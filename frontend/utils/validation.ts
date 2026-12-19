export interface FieldValidationResult {
  valid: boolean;
  message?: string;
}

export function validateEmail(email: string): FieldValidationResult {
  if (!email.trim()) {
    return { valid: false, message: 'Email address is required' };
  }
  if (!/\S+@\S+\.\S+/.test(email)) {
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

export function validateLoginForm(email: string, password: string) {
  const emailResult = validateEmail(email);
  const passwordResult = validateRequired(password, 'Password');
  return {
    emailError: emailResult.valid ? '' : emailResult.message ?? '',
    passwordError: passwordResult.valid ? '' : passwordResult.message ?? '',
    isValid: emailResult.valid && passwordResult.valid,
  };
}
