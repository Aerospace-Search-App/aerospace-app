import Feather from '@expo/vector-icons/Feather';
import { useQuery } from '@tanstack/react-query';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Animated, Pressable, StyleSheet, View } from 'react-native';

import { endpoints } from '../lib/api';
import { radius, space, useTheme } from '../theme';
import { AppText, Eyebrow } from './ui';

const ROTATE_MS = 14000;

/** Giriş ekranındaki "Biliyor muydun?" kartı: standartlardan kısa bilgiler, ara ara kendiliğinden değişir. */
export function DidYouKnow({ onAsk }: { onAsk?: (question: string) => void }) {
  const { colors } = useTheme();
  const facts = useQuery({ queryKey: ['learn-facts'], queryFn: () => endpoints.learnFacts([], 12), staleTime: 10 * 60_000, retry: 1 });
  const [i, setI] = useState(0);
  const fade = useRef(new Animated.Value(1)).current;
  const paused = useRef(false);
  const list = facts.data ?? [];

  const go = useCallback(
    (delta: number) => {
      if (list.length < 2) return;
      Animated.timing(fade, { toValue: 0, duration: 160, useNativeDriver: true }).start(() => {
        setI((x) => (x + delta + list.length) % list.length);
        Animated.timing(fade, { toValue: 1, duration: 220, useNativeDriver: true }).start();
      });
    },
    [list.length, fade],
  );

  useEffect(() => {
    if (list.length < 2) return;
    const t = setInterval(() => {
      if (!paused.current) go(1);
    }, ROTATE_MS);
    return () => clearInterval(t);
  }, [list.length, go]);

  if (!list.length) return null; // sunucu içeriği yoksa kart sessizce gizlenir
  const f = list[i % list.length];

  return (
    <View
      style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border, borderLeftColor: colors.warning }]}
      onTouchStart={() => (paused.current = true)}
      onTouchEnd={() => setTimeout(() => (paused.current = false), 6000)}
    >
      <View style={styles.head}>
        <View style={[styles.bulb, { backgroundColor: colors.warningSoft }]}>
          <Feather name="zap" size={14} color={colors.warning} />
        </View>
        <Eyebrow color={colors.warning} style={{ flex: 1 }}>{`Biliyor muydun? • ${f.topic}`}</Eyebrow>
        <AppText variant="mono" color={colors.textSubtle}>{f.code}</AppText>
      </View>
      <Animated.View style={{ opacity: fade, gap: 6 }}>
        <AppText variant="heading">{f.title}</AppText>
        <AppText variant="small" color={colors.textMuted}>{f.text}</AppText>
      </Animated.View>
      <View style={styles.foot}>
        {f.ask && onAsk ? (
          <Pressable onPress={() => onAsk(f.ask!)} hitSlop={8} style={styles.link} accessibilityRole="button">
            <AppText variant="label" color={colors.primary}>Asistana sor</AppText>
            <Feather name="arrow-right" size={14} color={colors.primary} />
          </Pressable>
        ) : (
          <View />
        )}
        <Pressable onPress={() => go(1)} hitSlop={10} style={styles.link} accessibilityRole="button" accessibilityLabel="Sonraki bilgi">
          <AppText variant="label" color={colors.textMuted}>Sonraki</AppText>
          <Feather name="refresh-cw" size={13} color={colors.textMuted} />
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: { borderRadius: radius.md, borderWidth: 1, borderLeftWidth: 3, padding: space.lg, gap: 10 },
  head: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  bulb: { width: 24, height: 24, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  foot: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: 2 },
  link: { flexDirection: 'row', alignItems: 'center', gap: 5 },
});
