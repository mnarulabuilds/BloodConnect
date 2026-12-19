import React from 'react';
import { fireEvent, render, waitFor } from '@testing-library/react-native';
import LoginScreen from '@/app/(auth)/login';
import { useAuth } from '@/context/AuthContext';
import { router } from 'expo-router';

jest.mock('@/context/AuthContext', () => ({
  useAuth: jest.fn(),
}));

describe('LoginScreen', () => {
  const login = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
    (useAuth as jest.Mock).mockReturnValue({ login });
  });

  it('shows validation errors for empty credentials', () => {
    const { getByText } = render(<LoginScreen />);
    fireEvent.press(getByText('Secure Login'));
    expect(getByText('Email address is required')).toBeTruthy();
    expect(getByText('Password is required')).toBeTruthy();
    expect(login).not.toHaveBeenCalled();
  });

  it('signs in with valid credentials', async () => {
    login.mockResolvedValue(undefined);
    const { getByPlaceholderText, getByText } = render(<LoginScreen />);

    fireEvent.changeText(getByPlaceholderText('example@mail.com'), 'donor@demo.local');
    fireEvent.changeText(getByPlaceholderText('••••••••'), 'Password1');
    fireEvent.press(getByText('Secure Login'));

    await waitFor(() => {
      expect(login).toHaveBeenCalledWith('donor@demo.local', 'Password1');
      expect(router.replace).toHaveBeenCalledWith('/(tabs)');
    });
  });
});
