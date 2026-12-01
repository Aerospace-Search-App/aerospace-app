import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { RefreshControl, SectionList, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { AppHeader } from '../../components/brand';
import { DocumentCard } from '../../components/DocumentCard';
import { ClauseHitCard, DocumentRow } from '../../components/SearchResults';
import { AppText, Button, Card, EmptyState, ErrorBox, Icon, Loading, SearchField, SectionLabel, Segmented } from '../../components/ui';
import { endpoints } from '../../lib/api';
import type { DocumentItem, SearchHit } from '../../lib/types';
import { space, useTheme } from '../../theme';

type Cat = 'all' | 'civil' | 'defense';
const PAGE = 15;
const ISSUER_ORDER = ['SHGM', 'FAA', 'DoD', 'NASA', 'EASA'];

type Row = { kind: 'doc'; doc: DocumentItem } | { kind: 'docRow'; doc: DocumentItem } | { kind: 'hit'; hit: SearchHit } | { kind: 'ask' };

/** Standartlar — tek ekranda göz atma ve arama (kod, madde no veya serbest metin; TR/EN). */
export default function StandardsScreen() {
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();
  const params = useLocalSearchParams<{ q?: string }>();
  const [search, setSearch] = useState(params.q ?? '');
  const [q, setQ] = useState(params.q ?? '');
  const [cat, setCat] = useState<Cat>('all');
  const [limit, setLimit] = useState(PAGE);
  useEffect(() => {
    const t = setTimeout(() => setQ(search.trim()), 350);
    return () => clearTimeout(t);
  }, [search]);
  useEffect(() => setLimit(PAGE), [q, cat]);

  const searching = q.length >= 2;
  const category = cat === 'all' ? undefined : cat;
  const docs = useQuery({ queryKey: ['documents', '', cat], queryFn: () => endpoints.documents({ category }), enabled: !searching });
  const results = useQuery({
    queryKey: ['search', q, cat, limit],
    queryFn: () => endpoints.search(q, { category, limit }),
    enabled: searching,
    placeholderData: keepPreviousData,
  });
  const active = searching ? results : docs;

  const sections = useMemo(() => {
    if (searching) {
      const r = results.data;
      if (!r) return [];
      const out: { title: string; data: Row[] }[] = [];
      if (r.documents.length) out.push({ title: 'Standartlar', data: r.documents.map((doc) => ({ kind: 'docRow' as const, doc })) });
      out.push({
        title: r.total ? `İlgili maddeler · ${r.total}` : 'İlgili maddeler',
        data: [...r.hits.map((hit) => ({ kind: 'hit' as const, hit })), { kind: 'ask' as const }],
      });
      return out;
    }
    const groups = new Map<string, DocumentItem[]>();
    for (const d of docs.data ?? []) groups.set(d.issuer || 'Diğer', [...(groups.get(d.issuer || 'Diğer') ?? []), d]);
    const rank = (k: string) => (ISSUER_ORDER.indexOf(k) + 1 || 99);
    return [...groups.entries()]
      .sort((a, b) => rank(a[0]) - rank(b[0]) || a[0].localeCompare(b[0]))
      .map(([issuer, list]) => ({ title: `${issuer} · ${list.length}`, data: list.map((doc) => ({ kind: 'doc' as const, doc })) }));
  }, [searching, results.data, docs.data]);

  const terms = results.data?.highlight ?? [];
  const hasMore = !!results.data && results.data.total > results.data.hits.length && limit < 40;
  const noHits = searching && results.data && !results.data.hits.length && !results.data.documents.length;

  return (
    <View style={{ flex: 1, backgroundColor: colors.bg }}>
      <AppHeader title="Standartlar" />
      <SectionList
        sections={active.isLoading || active.isError || noHits ? [] : sections}
        keyExtractor={(r, i) => (r.kind === 'hit' ? `h${r.hit.chunk_id}` : r.kind === 'ask' ? 'ask' : `${r.kind}${r.doc.id}`) + i}
        stickySectionHeadersEnabled={false}
        keyboardShouldPersistTaps="handled"
        keyboardDismissMode="on-drag"
        contentContainerStyle={{ padding: space.lg, paddingBottom: insets.bottom + 24, flexGrow: 1 }}
        refreshControl={<RefreshControl refreshing={!searching && docs.isRefetching} onRefresh={() => void active.refetch()} tintColor={colors.primary} />}
        ListHeaderComponent={
          <View style={{ gap: space.md, marginBottom: space.sm }}>
            <SearchField
              value={search}
              onChangeText={setSearch}
              placeholder="Kod, madde no veya konu (ör. 882, 145.A.30, yıldırım)"
              returnKeyType="search"
              onSubmitEditing={() => setQ(search.trim())}
              autoCorrect={false}
            />
            <Segmented<Cat> value={cat} onChange={setCat} options={[{ value: 'all', label: 'Tümü' }, { value: 'civil', label: 'Sivil' }, { value: 'defense', label: 'Savunma' }]} />
            {active.isError ? <ErrorBox message={(active.error as Error).message} onRetry={() => active.refetch()} /> : null}
          </View>
        }
        renderSectionHeader={({ section }) => <SectionLabel title={section.title} style={{ marginTop: space.md, marginBottom: space.sm }} />}
        ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
        renderItem={({ item }) => {
          if (item.kind === 'doc') return <DocumentCard doc={item.doc} />;
          if (item.kind === 'docRow') return <DocumentRow doc={item.doc} />;
          if (item.kind === 'hit') return <ClauseHitCard hit={item.hit} terms={terms} />;
          return (
            <View style={{ gap: 10, marginTop: 4 }}>
              {hasMore ? (
                <Button title="Daha fazla madde göster" variant="secondary" size="md" loading={results.isFetching} onPress={() => setLimit((l) => Math.min(l + PAGE, 40))} />
              ) : null}
              <AskCard q={q} />
            </View>
          );
        }}
        ListEmptyComponent={
          active.isLoading ? (
            <Loading label={searching ? 'Aranıyor…' : 'Standartlar yükleniyor…'} />
          ) : active.isError ? undefined : noHits ? (
            <View style={{ gap: space.lg }}>
              <EmptyState icon="search" title="Sonuç bulunamadı" message="Farklı bir terim, standart kodu (ör. AC 20-115D) veya madde numarası deneyin." />
              <AskCard q={q} />
            </View>
          ) : (
            <EmptyState
              icon="book-open"
              title="Henüz standart yok"
              message="Sunucu açılışta kamuya açık standartları indirir; birkaç dakika sonra tekrar bakın. Yönetim panelinden (http://<bilgisayar-ip>:8000/admin) PDF de yükleyebilirsiniz."
            />
          )
        }
      />
    </View>
  );
}

function AskCard({ q }: { q: string }) {
  const { colors } = useTheme();
  return (
    <Card
      onPress={() => router.dismissTo({ pathname: '/home', params: { ask: q, t: String(Date.now()) } })}
      style={{ flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: colors.hero, borderColor: colors.hero }}
    >
      <Icon name="message-circle" size={20} color={colors.primary} />
      <View style={{ flex: 1 }}>
        <AppText variant="label">Asistana sor</AppText>
        <AppText variant="caption" color={colors.textMuted} numberOfLines={1}>“{q}” için kaynaklı bir cevap al</AppText>
      </View>
      <Icon name="arrow-right" size={18} color={colors.primary} />
    </Card>
  );
}
