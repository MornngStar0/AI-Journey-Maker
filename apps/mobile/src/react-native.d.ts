declare module "react-native" {
  import type { ComponentType, ReactNode } from "react";
  export const Platform: { OS: "ios" | "android" | "windows" | "macos" | "web" };
  export const SafeAreaView: ComponentType<{ style?: unknown; children?: ReactNode }>;
  export const View: ComponentType<{ style?: unknown; children?: ReactNode }>;
  export const Text: ComponentType<{ style?: unknown; children?: ReactNode }>;
  export const TouchableOpacity: ComponentType<{ style?: unknown; onPress?: () => void; children?: ReactNode }>;
  export const StyleSheet: {
    create: <T extends Record<string, Record<string, unknown>>>(styles: T) => T;
  };
}
