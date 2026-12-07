import Feather from '@expo/vector-icons/Feather';
import { useQuery } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import { FlatList, Platform, Pressable, ScrollView, StyleSheet, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { AppHeader } from '../../components/brand';
import { AppText, Button, Card, Chip, ErrorBox, Eyebrow, IconTile, InfoNote, Tag, TypingDots } from '../../components/ui';
import { endpoints } from '../../lib/api';
import type { CoachReply, CoachStandard } from '../../lib/types';
import { useKeyboardInset } from '../../lib/useKeyboardInset';
import { radius, space, type, useTheme } from '../../theme';

type Turn =
  | { id: number; role: 'user'; text: string }
  | { id: number; role: 'coach'; text: string; reply?: CoachReply; pending?: boolean; failed?: boolean };

let nextId = 1;

/** Eğitim modülü: projeni anlat, hangi standartlara neden dikkat etmen gerektiğini öğren. */
export default function LearnScreen() {
  const { colors } = useTheme();
  const safe = useSafeAreaInsets();
  const { ref: rootRef, inset } = useKeyboardInset();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState('');
  const [focused, setFocused] = useState(false);
  const [busy, setBusy] = useState(false);
  const listRef = useRef<FlatList<Turn>>(null);
  const starters = useQuery({ queryKey: ['learn-starters'], queryFn: endpoints.learnStarters, staleTime: Infinity });

  useEffect(() => {
    if (turns.length) requestAnimationFrame(() => listRef.current?.scrollToEnd({ animated: true }));
  }, [turns.length, inset]);

  const send = useCallback(
    async (text?: string) => {
      const q = (text ?? input).trim();
      if (!q || busy) return;
      setInput('');
      setBusy(true);
      const history = turns
        .filter((t) => !(t.role === 'coach' && (t.pending || t.failed)))
        .slice(-8)
        .map((t) => ({ role: t.role === 'user' ? ('user' as const) : ('assistant' as const), content: t.text }));
      const uid = nextId++;
      const cid = nextId++;
      setTurns((t) => [...t.filter((x) => !(x.role === 'coach' && x.failed)), { id: uid, role: 'user', text: q }, { id: cid, role: 'coach', text: '', pending: true }]);
      try {
        const reply = await endpoints.learnCoach(q, history);
        setTurns((t) => t.map((x) => (x.id === cid ? { id: cid, role: 'coach', text: reply.reply, reply } : x)));
      } catch (e) {
        setTurns((t) => t.map((x) => (x.id === cid ? { id: cid, role: 'coach', text: (e as Error).message, failed: true } : x)));
        setInput(q);
      } finally {
        setBusy(false);
      }
    },
    [input, busy, turns],
  );

  const askAssistant = (q: string) => router.dismissTo({ pathname: '/home', params: { ask: q, t: String(Date.now()) } });

  const empty = (
    <View style={{ gap: space.lg }}>
      <View style={[styles.hero, { backgroundColor: colors.hero }]}>
        <Eyebrow>Eğitim modülü</Eyebrow>
        <AppText variant="display" style={{ fontSize: 24, lineHeight: 30 }}>Projeni anlat, standartları birlikte öğrenelim</AppText>
        <AppText variant="small" color={colors.textMuted}>
          Dron, uçuş yazılımı veya elektronik kart, ne yaptığını yaz. Hangi standartlara neden dikkat etmen gerektiğini ve ilk adımlarını kısaca anlatırım.
        </AppText>
      </View>
      <AppText variant="heading">Şöyle başlayabilirsin</AppText>
      <View style={{ gap: 10 }}>
        {(starters.data ?? []).map((s) => (
          <Card key={s} onPress={() => send(s)} style={styles.starter}>
            <IconTile icon="message-circle" size={36} />
            <AppText variant="small" style={{ flex: 1 }}>{s}</AppText>
            <Feather name="chevron-right" size={18} color={colors.textSubtle} />
          </Card>
        ))}
      </View>
    </View>
  );

  return (
    <View ref={rootRef} style={{ flex: 1, backgroundColor: colors.bg }}>
      <AppHeader title="Eğitim" />
      <FlatList
        ref={listRef}
        data={turns}
        keyExtractor={(t) => String(t.id)}
        contentContainerStyle={styles.list}
        ListEmptyComponent={empty}
        keyboardShouldPersistTaps="handled"
        renderItem={({ item, index }) =>
          item.role === 'user' ? (
            <View style={[styles.userBubble, { backgroundColor: colors.primary }]}>
              <AppText color="#fff" selectable>{item.text}</AppText>
            </View>
          ) : (
            <CoachMessage turn={item} last={index === turns.length - 1} onSend={send} onAsk={askAssistant} />
          )
        }
      />
      <View style={[styles.bar, { backgroundColor: colors.surface, borderTopColor: colors.border, paddingBottom: 10 + (inset > 0 ? inset : safe.bottom) }]}>
        <View style={[styles.composer, { borderColor: focused ? colors.primary : colors.border, borderWidth: focused ? 1.5 : 1 }]}>
          <TextInput
            value={input}
            onChangeText={setInput}
            onFocus={() => setFocused(true)}
            onBlur={() => setFocused(false)}
            placeholder={turns.length ? 'Ayrıntı ekle veya soru sor...' : 'Projeni kısaca anlat...'}
            placeholderTextColor={colors.textSubtle}
            multiline
            numberOfLines={Platform.OS === 'web' ? 1 : undefined}
            maxLength={1500}
            style={[styles.input, { color: colors.text }]}
            accessibilityLabel="Proje açıklaması"
          />
          <Pressable
            onPress={() => send()}
            disabled={!input.trim() || busy}
            accessibilityRole="button"
            accessibilityLabel="Gönder"
            style={[styles.send, { backgroundColor: input.trim() && !busy ? colors.primary : colors.disabled }]}
          >
            <Feather name="arrow-up" size={18} color={input.trim() && !busy ? '#fff' : colors.onDisabled} />
          </Pressable>
        </View>
      </View>
    </View>
  );
}

function CoachMessage({ turn, last, onSend, onAsk }: { turn: Extract<Turn, { role: 'coach' }>; last: boolean; onSend: (q: string) => void; onAsk: (q: string) => void }) {
  const { colors } = useTheme();
  const [all, setAll] = useState(false);
  if (turn.pending) {
    return (
      <View style={[styles.coach, { backgroundColor: colors.surface, borderColor: colors.border, borderLeftColor: colors.primary }]}>
        <Eyebrow>Eğitmen • Projen inceleniyor</Eyebrow>
        <TypingDots />
      </View>
    );
  }
  if (turn.failed) return <ErrorBox message={turn.text} />;
  const r = turn.reply;
  return (
    <View style={{ gap: space.md }}>
      <View style={[styles.coach, { backgroundColor: colors.surface, borderColor: colors.border, borderLeftColor: colors.primary }]}>
        <Eyebrow>{r?.mode === 'ai' ? 'Eğitmen • Yapay zekâ destekli' : 'Eğitmen • Rehber'}</Eyebrow>
        <AppText selectable>{turn.text}</AppText>
        {r?.topics.length ? (
          <View style={styles.tags}>{r.topics.map((t) => <Tag key={t} label={t} tone="info" />)}</View>
        ) : null}
      </View>
      {r?.standards.slice(0, all ? undefined : 3).map((s) => <StandardCard key={s.code} s={s} onAsk={onAsk} />)}
      {r && !all && r.standards.length > 3 ? <Button title={`Tümünü göster · ${r.standards.length}`} variant="soft" onPress={() => setAll(true)} /> : null}
      {r?.pitfalls.length ? (
        <View style={[styles.pitfalls, { backgroundColor: colors.warningSoft }]}>
          <View style={styles.row}>
            <Feather name="alert-triangle" size={14} color={colors.onWarningSoft} />
            <AppText variant="label" color={colors.onWarningSoft}>Sık yapılan hatalar</AppText>
          </View>
          {r.pitfalls.map((p) => (
            <AppText key={p} variant="small" color={colors.onWarningSoft}>{`• ${p}`}</AppText>
          ))}
        </View>
      ) : null}
      {last && r?.questions.length ? (
        <View style={{ gap: 8 }}>
          <AppText variant="caption" color={colors.textMuted}>Daha iyi yönlendirebilmem için:</AppText>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }} keyboardShouldPersistTaps="handled">
            {r.questions.map((q) => <Chip key={q} label={q} onPress={() => onSend(q)} />)}
          </ScrollView>
        </View>
      ) : null}
      {last && r?.standards.length ? <InfoNote tone="warning">Bu bir başlangıç rehberidir; kesin hüküm için standardın güncel resmî metnini esas alın.</InfoNote> : null}
    </View>
  );
}

function StandardCard({ s, onAsk }: { s: CoachStandard; onAsk: (q: string) => void }) {
  const { colors } = useTheme();
  const [open, setOpen] = useState(false);
  return (
    <Card style={{ gap: 8 }}>
      <Pressable onPress={() => setOpen((o) => !o)} accessibilityRole="button" style={styles.row}>
        <View style={{ flex: 1, gap: 2 }}>
          <Eyebrow>{[s.issuer, s.topic].filter(Boolean).join(' • ')}</Eyebrow>
          <AppText variant="heading">{s.code}</AppText>
        </View>
        <Feather name={open ? 'chevron-up' : 'chevron-down'} size={18} color={colors.textSubtle} />
      </Pressable>
      <AppText variant="small" color={colors.textMuted}>{s.why}</AppText>
      {open && s.todo.length ? (
        <View style={{ gap: 4 }}>
          <AppText variant="label">İlk adımlar</AppText>
          {s.todo.map((t) => (
            <View key={t} style={[styles.row, { alignItems: 'flex-start' }]}>
              <Feather name="check-circle" size={14} color={colors.success} style={{ marginTop: 2 }} />
              <AppText variant="small" style={{ flex: 1 }}>{t}</AppText>
            </View>
          ))}
        </View>
      ) : null}
      <View style={[styles.row, { gap: 16 }]}>
        {s.todo.length && !open ? (
          <Pressable onPress={() => setOpen(true)} hitSlop={8}>
            <AppText variant="label" color={colors.textMuted}>{`İlk adımlar · ${s.todo.length}`}</AppText>
          </Pressable>
        ) : null}
        {s.ask ? (
          <Pressable onPress={() => onAsk(s.ask!)} hitSlop={8} style={styles.row}>
            <AppText variant="label" color={colors.primary}>Asistana sor</AppText>
            <Feather name="arrow-right" size={14} color={colors.primary} />
          </Pressable>
        ) : null}
        {s.document_id ? (
          <Pressable onPress={() => router.push(`/document/${s.document_id}`)} hitSlop={8} style={styles.row}>
            <AppText variant="label" color={colors.primary}>Standardı aç</AppText>
            <Feather name="book-open" size={13} color={colors.primary} />
          </Pressable>
        ) : null}
      </View>
    </Card>
  );
}

const styles = StyleSheet.create({
  list: { padding: space.lg, gap: space.lg, paddingBottom: space.xl, flexGrow: 1 },
  hero: { borderRadius: 18, padding: 20, gap: 8 },
  starter: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 12 },
  userBubble: { alignSelf: 'flex-end', maxWidth: '82%', paddingHorizontal: 16, paddingVertical: 12, borderRadius: 16 },
  coach: { borderRadius: 14, borderWidth: 1, borderLeftWidth: 3, padding: 14, gap: 10 },
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  pitfalls: { borderRadius: radius.md, padding: 14, gap: 6 },
  bar: { paddingHorizontal: space.md, paddingTop: 8, borderTopWidth: StyleSheet.hairlineWidth },
  composer: { flexDirection: 'row', alignItems: 'flex-end', gap: 6, borderRadius: radius.md, paddingLeft: 10, paddingRight: 6, paddingVertical: 6 },
  input: { flex: 1, ...type.body, maxHeight: 120, minHeight: 36, paddingTop: Platform.OS === 'ios' ? 8 : 6, paddingBottom: 6, ...(Platform.OS === 'web' ? ({ outlineStyle: 'none' } as object) : null) },
  send: { width: 36, height: 36, borderRadius: 10, alignItems: 'center', justifyContent: 'center' },
});
