import React, { useState } from "react";
import { Platform, SafeAreaView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { buildMobileScreenEvent, getMobileCapabilities } from "./platformCapabilities";

export default function App() {
  const platform = Platform.OS === "ios" ? "ios" : "android";
  const capabilities = getMobileCapabilities(platform);
  const [recording, setRecording] = useState(false);
  const [queuedEvents, setQueuedEvents] = useState<number>(0);

  const handleToggle = () => {
    if (!recording) {
      setRecording(true);
      const ev = buildMobileScreenEvent({
        platform,
        sessionId: "00000000-0000-0000-0000-000000000000",
        sourceId: "00000000-0000-0000-0000-000000000001",
        sequenceNumber: queuedEvents + 1,
        screenLabel: "Mobile Capture Started",
        startedAtMs: Date.now(),
      });
      if (ev) setQueuedEvents((c) => c + 1);
    } else {
      setRecording(false);
    }
  };

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.card}>
        <Text style={styles.title}>AI Journey Maker Mobile</Text>
        <Text style={styles.subtitle}>Platform: {capabilities.platform.toUpperCase()}</Text>
        <Text style={styles.meta}>{capabilities.screen_capture_mechanism}</Text>
        <View style={styles.banner}>
          <Text style={styles.bannerText}>
            {recording ? "RECORDING ACTIVE (Visible Notification Shown)" : "Idle — User authorization required"}
          </Text>
        </View>
        <TouchableOpacity style={styles.button} onPress={handleToggle}>
          <Text style={styles.buttonText}>{recording ? "Stop Capture" : "Start Authorized Capture"}</Text>
        </TouchableOpacity>
        <Text style={styles.meta}>Buffered Events: {queuedEvents}</Text>
        {capabilities.limitations.map((lim) => (
          <Text key={lim} style={styles.limitText}>• {lim}</Text>
        ))}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#f8fafc", padding: 16, justifyContent: "center" },
  card: { backgroundColor: "#ffffff", borderRadius: 12, padding: 20, borderWidth: 1, borderColor: "#e2e8f0" },
  title: { fontSize: 18, fontWeight: "700", color: "#0f172a" },
  subtitle: { fontSize: 13, fontWeight: "600", color: "#4f46e5", marginTop: 4 },
  meta: { fontSize: 12, color: "#475569", marginTop: 8 },
  banner: { backgroundColor: "#f1f5f9", padding: 10, borderRadius: 8, marginTop: 12 },
  bannerText: { fontSize: 12, fontWeight: "600", color: "#0f172a" },
  button: { backgroundColor: "#4f46e5", padding: 12, borderRadius: 8, marginTop: 14, alignItems: "center" },
  buttonText: { color: "#ffffff", fontWeight: "600", fontSize: 14 },
  limitText: { fontSize: 11, color: "#64748b", marginTop: 4 },
});
