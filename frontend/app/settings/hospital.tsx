import React, { useState } from 'react';
import { Text, TextInput, TouchableOpacity, StyleSheet, useColorScheme, ActivityIndicator } from 'react-native';
import { router } from 'expo-router';
import { Colors, Spacing } from '@/constants/theme';
import { userService } from '@/utils/api';
import { useToast } from '@/context/ToastContext';
import { useAuth } from '@/context/AuthContext';

export default function HospitalVerificationScreen() {
  const theme = Colors[(useColorScheme() ?? 'light') as 'light' | 'dark'];
  const { showToast } = useToast();
  const { updateUser } = useAuth();
  const [license, setLicense] = useState('');
  const [name, setName] = useState('');
  const [loading, setLoading] = useState(false);

  const submit = async () => {
    setLoading(true);
    try {
      await userService.submitHospitalVerification({ hospitalLicense: license, hospitalName: name || undefined });
      await updateUser({});
      showToast({ message: 'Verification submitted for admin review', type: 'success' });
      router.back();
    } catch {
      showToast({ message: 'Could not submit verification', type: 'error' });
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <TouchableOpacity onPress={() => router.back()} style={{ padding: Spacing.xl, paddingTop: 64 }}>
        <Text style={{ color: theme.primary }}>Back</Text>
      </TouchableOpacity>
      <Text style={[styles.title, { color: theme.text }]}>Hospital verification</Text>
      <TextInput style={[styles.input, { color: theme.text, borderColor: theme.border }]} placeholder="Hospital name" placeholderTextColor={theme.textSecondary} value={name} onChangeText={setName} />
      <TextInput style={[styles.input, { color: theme.text, borderColor: theme.border }]} placeholder="License number" placeholderTextColor={theme.textSecondary} value={license} onChangeText={setLicense} />
      <TouchableOpacity style={[styles.btn, { backgroundColor: theme.primary }]} onPress={submit} disabled={loading || license.trim().length < 3}>
        {loading ? <ActivityIndicator color="#FFF" /> : <Text style={styles.btnText}>Submit for review</Text>}
      </TouchableOpacity>
    </>
  );
}

const styles = StyleSheet.create({
  title: { fontSize: 24, fontWeight: 'bold', marginHorizontal: Spacing.xl, marginBottom: 16 },
  input: { marginHorizontal: Spacing.xl, borderWidth: 1, borderRadius: 12, height: 50, paddingHorizontal: 12, marginBottom: 12 },
  btn: { marginHorizontal: Spacing.xl, height: 50, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  btnText: { color: '#FFF', fontWeight: 'bold' },
});
