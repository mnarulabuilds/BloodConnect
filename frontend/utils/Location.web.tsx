const getBrowserPosition = (): Promise<{ coords: { latitude: number; longitude: number } }> =>
  new Promise((resolve, reject) => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      reject(new Error('Geolocation unavailable'));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) =>
        resolve({
          coords: {
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
          },
        }),
      (error) => reject(error),
      { enableHighAccuracy: false, timeout: 10000 }
    );
  });

export const requestForegroundPermissionsAsync = async () => {
  if (typeof navigator === 'undefined' || !navigator.geolocation) {
    return { status: 'denied' };
  }
  try {
    await getBrowserPosition();
    return { status: 'granted' };
  } catch {
    return { status: 'denied' };
  }
};

export const getCurrentPositionAsync = async () => getBrowserPosition();

export const reverseGeocodeAsync = async ({ latitude, longitude }: { latitude: number; longitude: number }) => [
  { city: `${latitude.toFixed(2)}, ${longitude.toFixed(2)}`, region: '', country: '' },
];

export default {
  requestForegroundPermissionsAsync,
  getCurrentPositionAsync,
  reverseGeocodeAsync,
};
