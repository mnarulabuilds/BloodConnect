import React, { useState } from 'react';
import { ActivityIndicator, StyleSheet, Text, TextInput, TouchableOpacity, View, useColorScheme } from 'react-native';
import { router, useLocalSearchParams } from 'expo-router';
import { Colors, Spacing } from '@/constants/theme';
import { authService, userService } from '@/utils/api';
import { useToast } from '@/context/ToastContext';
import { useAuth } from '@/context/AuthContext';
import { storage } from '@/utils/storage';

export default function VerifyEmailScreen() {
  const theme = Colors[(useColorScheme() ?? 'light') as 'light' | 'dark'];
  const { token } = useLocalSearchParams<{ token?: string }>();
  const { showToast } = useToast();
  const { updateUser } = useAuth();
  const [value, setValue] = useState(token ? String(token) : '');
  const [loading, setLoading] = useState(false);

  const verify = async () => {
    setLoading(true);
    try {
      await authService.verifyEmail(value.trim());
      try {
        const me = await userService.getMe();
        await storage.setItem('user', JSON.stringify(me.data.data));
        await updateUser({});
      } catch {
        // Session may be absent after a login denial; verification itself already succeeded.
      }
      showToast({ message: 'Email verified', type: 'success' });
      router.replace('/(tabs)');
    } catch {
      showToast({ message: 'Invalid or expired verification token', type: 'error' });
    } finally {
      setLoading(false);
    }
  };

  const resend = async () => {
    try {
      await authService.resendVerification();
      showToast({ message: 'Verification email sent if required', type: 'success' });
    } catch {
      showToast({ message: 'Could not resend verification email', type: 'error' });
    }
  };

  return (
    <View style={[styles.container, { backgroundColor: theme.background }]}>
      <Text style={[styles.title, { color: theme.text }]}>Verify your email</Text>
      <Text style={{ color: theme.textSecondary, marginBottom: 16 }}>
        Paste the token from your verification email, then continue.
      </Text>
      <TextInput
        style={[styles.input, { color: theme.text, borderColor: theme.border, backgroundColor: theme.surface }]}
        value={value}
        onChangeText={setValue}
        placeholder="Verification token"
        placeholderTextColor={theme.textSecondary}
        autoCapitalize="none"
      />
      <TouchableOpacity style={[styles.btn, { backgroundColor: theme.primary }]} onPress={verify} disabled={loading}>
        {loading ? <ActivityIndicator color="#FFF" /> : <Text style={styles.btnText}>Verify email</Text>}
      </TouchableOpacity>
      <TouchableOpacity onPress={resend} style={{ marginTop: 16 }}>
        <Text style={{ color: theme.primary, fontWeight: '700' }}>Resend verification email</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: Spacing.xl, paddingTop: 80 },
  title: { fontSize: 28, fontWeight: 'bold', marginBottom: 8 },
  input: { borderWidth: 1, borderRadius: 12, height: 52, paddingHorizontal: 14, marginBottom: 16 },
  btn: { height: 52, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  btnText: { color: '#FFF', fontWeight: 'bold' },
});
