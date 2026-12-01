import Feather from '@expo/vector-icons/Feather';
import { router } from 'expo-router';
import { Fragment, useMemo } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { DocumentItem, SearchHit } from '../lib/types';
import { fonts, radius, type, useTheme } from '../theme';
import { AppText, Card, Eyebrow, IconTile } from './ui';

const WORD_CHAR = /[0-9A-Za-zÇĞİÖŞÜçğıöşü]/;

function escapeRe(s: string) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

/** Metindeki arama terimlerini (kelime başında eşleşenleri) vurgular. */
export function Highlight({ text, terms, numberOfLines, color }: { text: string; terms: string[]; numberOfLines?: number; color?: string }) {
  const { colors } = useTheme();
  const parts = useMemo(() => {
    const clean = terms.filter((t) => t.length >= 3).sort((a, b) => b.length - a.length);
    if (!clean.length) return [{ t: text, hl: false }];
    const re = new RegExp(`(${clean.map(escapeRe).join('|')})`, 'gi');
    const out: { t: string; hl: boolean }[] = [];
    let last = 0;
    let m: RegExpExecArray | null;
    while ((m = re.exec(text))) {
      const start = m.index;
      if (start > 0 && WORD_CHAR.test(text[start - 1])) continue; // kelime ortası değil, başı olmalı
      if (start > last) out.push({ t: text.slice(last, start), hl: false });
      // eşleşmeyi kelimenin sonuna kadar uzat ("doğrula" → "doğrulama")
      let end = start + m[0].length;
      while (end < text.length && WORD_CHAR.test(text[end]) && end - start < 30) end++;
      out.push({ t: text.slice(start, end), hl: true });
      last = end;
      re.lastIndex = end;
    }
    if (last < text.length) out.push({ t: text.slice(last), hl: false });
    return out;
  }, [text, terms]);

  return (
    <Text style={[type.caption, { color: color ?? colors.textMuted, lineHeight: 18 }]} numberOfLines={numberOfLines}>
      {parts.map((p, i) =>
        p.hl ? (
          <Text key={i} style={{ color: colors.text, fontFamily: fonts.semibold, backgroundColor: colors.primarySoft }}>
            {p.t}
          </Text>
        ) : (
          <Fragment key={i}>{p.t}</Fragment>
        ),
      )}
    </Text>
  );
}

/** Madde sonucu kartı: kaynak etiketi, madde no + başlık, vurgulu kesit, sayfa. */
export function ClauseHitCard({ hit, terms, showDocument = true }: { hit: SearchHit; terms: string[]; showDocument?: boolean }) {
  const { colors } = useTheme();
  const title = [hit.clause_ref, hit.heading].filter(Boolean).join(' — ') || `Sayfa ${hit.page_start}`;
  return (
    <Card onPress={() => router.push(`/source/${hit.chunk_id}`)} style={{ gap: 6 }}>
      {showDocument ? (
        <View style={styles.row}>
          <Eyebrow style={{ flex: 1 }}>{[hit.issuer, hit.code].filter(Boolean).join(' • ')}</Eyebrow>
          <AppText variant="caption" color={colors.textSubtle}>s. {hit.page_start}</AppText>
        </View>
      ) : null}
      <AppText variant="label" numberOfLines={2}>{title}</AppText>
      <Highlight text={hit.snippet} terms={terms} numberOfLines={4} />
      {!showDocument ? <AppText variant="caption" color={colors.textSubtle}>Sayfa {hit.page_start}</AppText> : null}
    </Card>
  );
}

/** Arama sonuçlarındaki kısa standart satırı. */
export function DocumentRow({ doc }: { doc: DocumentItem }) {
  const { colors } = useTheme();
  return (
    <Pressable
      onPress={() => router.push(`/document/${doc.id}`)}
      accessibilityRole="button"
      style={({ pressed }) => [styles.docRow, { backgroundColor: colors.surface, borderColor: colors.border, opacity: pressed ? 0.85 : 1 }]}
    >
      <IconTile icon={doc.category === 'defense' ? 'shield' : 'navigation'} size={36} tone={doc.category === 'defense' ? 'neutral' : 'primary'} />
      <View style={{ flex: 1, gap: 2 }}>
        <Eyebrow>{[doc.issuer, doc.code].filter(Boolean).join(' • ')}</Eyebrow>
        <AppText variant="label" numberOfLines={1}>{doc.title}</AppText>
      </View>
      <Feather name="chevron-right" size={18} color={colors.textSubtle} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  docRow: { flexDirection: 'row', alignItems: 'center', gap: 12, padding: 12, borderRadius: radius.md, borderWidth: 1 },
});
