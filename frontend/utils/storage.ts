import { Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';
import AsyncStorage from '@react-native-async-storage/async-storage';

const SECURE_KEYS = ['accessToken', 'refreshToken'];
const memoryStore = new Map<string, string>();

function webStore(): Storage | null {
  if (typeof sessionStorage === 'undefined') return null;
  return sessionStorage;
}

export const storage = {
  async setItem(key: string, value: string) {
    if (Platform.OS === 'web') {
      if (key === 'accessToken') {
        memoryStore.set(key, value);
        return;
      }
      try {
        webStore()?.setItem(key, value);
      } catch (e) {
        console.error('sessionStorage failed', e);
      }
    } else if (SECURE_KEYS.includes(key)) {
      await SecureStore.setItemAsync(key, value);
    } else {
      await AsyncStorage.setItem(key, value);
    }
  },

  async getItem(key: string): Promise<string | null> {
    if (Platform.OS === 'web') {
      if (key === 'accessToken') {
        return memoryStore.get(key) ?? null;
      }
      return webStore()?.getItem(key) ?? null;
    } else if (SECURE_KEYS.includes(key)) {
      return await SecureStore.getItemAsync(key);
    } else {
      return await AsyncStorage.getItem(key);
    }
  },

  async removeItem(key: string) {
    if (Platform.OS === 'web') {
      memoryStore.delete(key);
      webStore()?.removeItem(key);
    } else if (SECURE_KEYS.includes(key)) {
      await SecureStore.deleteItemAsync(key);
    } else {
      await AsyncStorage.removeItem(key);
    }
  },
};
