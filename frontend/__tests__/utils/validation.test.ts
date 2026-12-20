import { isAllowedAvatarDataUrl, validateEmail, validateLoginForm, validatePassword, validatePhone, validateRequired } from '@/utils/validation';

describe('validation utils', () => {
  it('validates email presence and format', () => {
    expect(validateEmail('').valid).toBe(false);
    for (const invalid of ['bad', 'a@@example.com', 'a@b..com', 'x a@b.com', 'a@b.com extra']) {
      expect(validateEmail(invalid).valid).toBe(false);
    }
    expect(validateEmail('user@example.com').valid).toBe(true);
  });

  it('validates required fields', () => {
    expect(validateRequired('  ', 'Password').message).toContain('Password');
    expect(validateRequired('secret', 'Password').valid).toBe(true);
  });

  it('validates login form aggregate', () => {
    const invalid = validateLoginForm('', '');
    expect(invalid.isValid).toBe(false);
    expect(invalid.emailError).toBeTruthy();
    expect(invalid.passwordError).toBeTruthy();

    const valid = validateLoginForm('user@example.com', 'Password1');
    expect(valid.isValid).toBe(true);

    const emailOnlyInvalid = validateLoginForm('not-an-email', 'Password1');
    expect(emailOnlyInvalid.isValid).toBe(false);
    expect(emailOnlyInvalid.passwordError).toBe('');
  });

  it('validates password strength and phone format', () => {
    expect(validatePassword('').valid).toBe(false);
    expect(validatePassword('short').valid).toBe(false);
    expect(validatePassword('a'.repeat(73) + 'A1').valid).toBe(false);
    expect(validatePassword('password1').valid).toBe(false);
    expect(validatePassword('Password').valid).toBe(false);
    expect(validatePassword('Password1').valid).toBe(true);
    expect(validatePhone('').valid).toBe(false);
    expect(validatePhone('123').valid).toBe(false);
    expect(validatePhone('1234567890').valid).toBe(true);
  });

  it('allows raster avatar data URLs and rejects SVG or script payloads', () => {
    expect(isAllowedAvatarDataUrl('')).toBe(true);
    expect(isAllowedAvatarDataUrl('data:image/jpeg;base64,/9j/AA==')).toBe(true);
    expect(isAllowedAvatarDataUrl('data:image/png;base64,iVBORw0KGgo=')).toBe(true);
    expect(isAllowedAvatarDataUrl('data:image/svg+xml;base64,PHN2Zz4=')).toBe(false);
    expect(isAllowedAvatarDataUrl('data:text/html;base64,PHNjcmlwdD4=')).toBe(false);
    expect(isAllowedAvatarDataUrl('javascript:alert(1)')).toBe(false);
  });
});
