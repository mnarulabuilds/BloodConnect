import React from 'react';
import { ScrollView, Text, TouchableOpacity, StyleSheet, useColorScheme } from 'react-native';
import { router } from 'expo-router';
import { Colors, Spacing } from '@/constants/theme';

export default function HelpScreen() {
  const theme = Colors[(useColorScheme() ?? 'light') as 'light' | 'dark'];
  return (
    <ScrollView style={{ flex: 1, backgroundColor: theme.background }} contentContainerStyle={styles.container}>
      <TouchableOpacity onPress={() => router.back()}><Text style={{ color: theme.primary, marginBottom: 16 }}>Back</Text></TouchableOpacity>
      <Text style={[styles.title, { color: theme.text }]}>Help & Support</Text>
      <Text style={[styles.body, { color: theme.textSecondary }]}>
        Use Find Donors to search compatible nearby donors. Recipients can post a request from Request Blood.
        Donors tap Help to accept a request and open a private chat. After donating, confirm the donation from My Requests.
        BloodConnect is a matching tool. Always follow hospital screening and emergency services for urgent care.
      </Text>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: Spacing.xl, paddingTop: 64 },
  title: { fontSize: 24, fontWeight: 'bold', marginBottom: 16 },
  body: { fontSize: 15, lineHeight: 22 },
});
