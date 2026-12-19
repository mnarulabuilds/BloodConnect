import React from 'react';
import { Switch, Text, View, TouchableOpacity, StyleSheet, useColorScheme } from 'react-native';
import { router } from 'expo-router';
import { Colors, Spacing } from '@/constants/theme';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';

export default function NotificationsSettingsScreen() {
  const theme = Colors[(useColorScheme() ?? 'light') as 'light' | 'dark'];
  const { user, updateUser } = useAuth();
  const { showToast } = useToast();

  return (
    <View style={[styles.container, { backgroundColor: theme.background }]}>
      <TouchableOpacity onPress={() => router.back()}><Text style={{ color: theme.primary, marginBottom: 16 }}>Back</Text></TouchableOpacity>
      <Text style={[styles.title, { color: theme.text }]}>Notifications</Text>
      <View style={styles.row}>
        <Text style={{ color: theme.text, flex: 1 }}>Blood request alerts</Text>
        <Switch
          value={user?.notificationsEnabled !== false}
          onValueChange={async (value) => {
            try {
              await updateUser({ notificationsEnabled: value });
            } catch {
              showToast({ message: 'Could not update notification settings', type: 'error' });
            }
          }}
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: Spacing.xl, paddingTop: 64 },
  title: { fontSize: 24, fontWeight: 'bold', marginBottom: 20 },
  row: { flexDirection: 'row', alignItems: 'center' },
});
