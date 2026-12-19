import React from 'react';
import { ScrollView, Text, TouchableOpacity, StyleSheet, useColorScheme } from 'react-native';
import { router } from 'expo-router';
import { Colors, Spacing } from '@/constants/theme';

export default function PrivacyScreen() {
  const theme = Colors[(useColorScheme() ?? 'light') as 'light' | 'dark'];
  return (
    <ScrollView style={{ flex: 1, backgroundColor: theme.background }} contentContainerStyle={styles.container}>
      <TouchableOpacity onPress={() => router.back()}><Text style={{ color: theme.primary, marginBottom: 16 }}>Back</Text></TouchableOpacity>
      <Text style={[styles.title, { color: theme.text }]}>Privacy & Security</Text>
      <Text style={[styles.body, { color: theme.textSecondary }]}>
        BloodConnect shows only signed-in members approximate donor locations, never exact GPS.
        Phone numbers and patient contact details stay hidden until a request is accepted or a chat is opened.
        Donation dates and medical answers are visible only on your own profile.
        You can delete your account at any time from Profile. Deletion removes your chats, messages, requests, and push tokens.
      </Text>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: Spacing.xl, paddingTop: 64 },
  title: { fontSize: 24, fontWeight: 'bold', marginBottom: 16 },
  body: { fontSize: 15, lineHeight: 22 },
});
