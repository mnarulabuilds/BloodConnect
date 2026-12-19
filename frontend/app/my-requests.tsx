import React, { useCallback, useState } from 'react';
import { ActivityIndicator, FlatList, StyleSheet, Text, TouchableOpacity, View, useColorScheme } from 'react-native';
import { router, useFocusEffect } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { Colors, Spacing } from '@/constants/theme';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { requestService } from '@/utils/api';
import type { BloodRequest } from '@/types';
import { EmptyState } from '@/components/ui/EmptyState';

export default function MyRequestsScreen() {
  const theme = Colors[(useColorScheme() ?? 'light') as 'light' | 'dark'];
  const { user } = useAuth();
  const { showToast } = useToast();
  const [requests, setRequests] = useState<BloodRequest[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await requestService.getRequestsPaginated({ mine: true, limit: 50 });
      setRequests(res.data.data);
    } catch {
      showToast({ message: 'Failed to load your requests', type: 'error' });
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  const act = async (fn: () => Promise<unknown>, success: string) => {
    try {
      await fn();
      showToast({ message: success, type: 'success' });
      await load();
    } catch (error: unknown) {
      const err = error as { response?: { data?: { error?: string } } };
      showToast({ message: err.response?.data?.error || 'Action failed', type: 'error' });
    }
  };

  return (
    <View style={[styles.container, { backgroundColor: theme.background }]}>
      <View style={[styles.header, { backgroundColor: theme.primary }]}>
        <TouchableOpacity onPress={() => router.back()}>
          <Ionicons name="arrow-back" size={22} color="#FFF" />
        </TouchableOpacity>
        <Text style={styles.title}>My Requests</Text>
      </View>
      {loading ? (
        <ActivityIndicator style={{ marginTop: 40 }} color={theme.primary} />
      ) : (
        <FlatList
          data={requests}
          keyExtractor={(item) => item._id}
          contentContainerStyle={{ padding: Spacing.lg }}
          ListEmptyComponent={<EmptyState icon="list-outline" title="No requests yet" message="Requests you create or accept will appear here." />}
          renderItem={({ item }) => {
            const isOwner = typeof item.requestor !== 'string' && item.requestor._id === user?.id;
            const isDonor = item.donor === user?.id;
            return (
              <View style={[styles.card, { backgroundColor: theme.surface, borderColor: theme.border }]}>
                <Text style={[styles.cardTitle, { color: theme.text }]}>{item.bloodGroup} • {item.hospital}</Text>
                <Text style={{ color: theme.textSecondary }}>{item.location} • {item.status}</Text>
                <View style={styles.actions}>
                  {isOwner && item.status === 'open' && (
                    <TouchableOpacity
                      style={styles.btn}
                      onPress={() => act(
                        () => requestService.updateRequest(item._id, { urgency: item.urgency === 'Critical' ? 'Urgent' : 'Critical' }),
                        'Request updated',
                      )}
                    >
                      <Text style={styles.btnText}>{item.urgency === 'Critical' ? 'Mark urgent' : 'Mark critical'}</Text>
                    </TouchableOpacity>
                  )}
                  {isOwner && item.status !== 'completed' && item.status !== 'cancelled' && (
                    <TouchableOpacity style={styles.btn} onPress={() => act(() => requestService.updateRequest(item._id, { status: 'cancelled' }), 'Request cancelled')}>
                      <Text style={styles.btnText}>Cancel</Text>
                    </TouchableOpacity>
                  )}
                  {isDonor && item.status === 'accepted' && !item.donorConfirmed && (
                    <TouchableOpacity style={styles.btn} onPress={() => act(() => requestService.confirmDonation(item._id), 'Donation confirmed')}>
                      <Text style={styles.btnText}>Confirm donation</Text>
                    </TouchableOpacity>
                  )}
                  {isOwner && item.status === 'accepted' && item.donorConfirmed && (
                    <TouchableOpacity style={styles.btn} onPress={() => act(() => requestService.updateRequest(item._id, { status: 'completed' }), 'Request completed')}>
                      <Text style={styles.btnText}>Mark completed</Text>
                    </TouchableOpacity>
                  )}
                </View>
              </View>
            );
          }}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  header: { paddingTop: 56, paddingHorizontal: 20, paddingBottom: 16, flexDirection: 'row', alignItems: 'center', gap: 12 },
  title: { color: '#FFF', fontSize: 20, fontWeight: 'bold' },
  card: { borderWidth: 1, borderRadius: 16, padding: 16, marginBottom: 12 },
  cardTitle: { fontWeight: '700', marginBottom: 4 },
  actions: { flexDirection: 'row', gap: 8, marginTop: 12, flexWrap: 'wrap' },
  btn: { backgroundColor: '#D32F2F', borderRadius: 10, paddingHorizontal: 12, paddingVertical: 8 },
  btnText: { color: '#FFF', fontWeight: '700' },
});
