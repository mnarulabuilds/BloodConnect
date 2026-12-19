import React from 'react';
import { View } from 'react-native';

type Coord = { latitude: number; longitude: number };

const MapView = ({
  children,
  style,
  initialRegion,
}: {
  children?: React.ReactNode;
  style?: object;
  initialRegion?: Coord & { latitudeDelta?: number; longitudeDelta?: number };
}) => {
  const lat = initialRegion?.latitude ?? 28.61;
  const lng = initialRegion?.longitude ?? 77.21;
  const src = `https://www.openstreetmap.org/export/embed.html?bbox=${lng - 0.08}%2C${lat - 0.08}%2C${lng + 0.08}%2C${lat + 0.08}&layer=mapnik&marker=${lat}%2C${lng}`;

  return (
    <View style={[{ flex: 1, minHeight: 320 }, style]}>
      {React.createElement('iframe', {
        title: 'Nearby donors map',
        src,
        style: { border: 0, width: '100%', height: '100%', minHeight: 320 },
      })}
      {children}
    </View>
  );
};

const Marker = (_props: { coordinate: Coord; title?: string; description?: string; pinColor?: string; children?: React.ReactNode }) => null;
const Callout = ({ children }: { children?: React.ReactNode }) => <>{children}</>;

export { MapView, Marker, Callout };
export default MapView;
