import { useEffect, useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { AppHeader, ServerDialog } from '../../components/brand';
import { AboutSheet, displayName, THEME_LABEL, ThemeSheet } from '../../components/overlays';
import { AppText, Avatar, Button, ErrorBox, ListRow, SectionLabel, Sheet, TextField } from '../../components/ui';
import { api, endpoints } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { radius, space, useTheme } from '../../theme';

const USERNAME_RE = /^[a-zA-Z0-9._-]{3,30}$/;

/** Ayarlar — hesap, şifre, tema, sunucu ve hakkında tek yerde. */
export default function SettingsScreen() {
  const { colors, pref } = useTheme();
  const { user, updateUser, signOut } = useAuth();
  const insets = useSafeAreaInsets();
  const [username, setUsername] = useState(user?.username ?? '');
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [sheet, setSheet] = useState<'theme' | 'server' | 'password' | 'about' | null>(null);

  useEffect(() => setUsername(user?.username ?? ''), [user?.username]);

  const invalid = username && !USERNAME_RE.test(username.trim()) ? '3-30 karakter; harf, rakam, nokta, alt çizgi.' : null;
  const changed = username.trim() !== (user?.username ?? '');

  const save = async () => {
    if (!changed || invalid || saving) return;
    setSaving(true);
    setMsg(null);
    try {
      const u = await endpoints.updateMe({ username: username.trim() });
      updateUser(u);
      setMsg({ ok: true, text: 'Kullanıcı adın güncellendi.' });
    } catch (e) {
      setMsg({ ok: false, text: (e as Error).message });
    } finally {
      setSaving(false);
    }
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }}>
      <AppHeader title="Ayarlar" />
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView contentContainerStyle={{ padding: space.xl, gap: space.lg, paddingBottom: insets.bottom + 32 }} keyboardShouldPersistTaps="handled">
          <View style={[styles.userCard, { backgroundColor: colors.primarySoft }]}>
            <Avatar name={displayName(user)} size={56} solid />
            <View style={{ flex: 1 }}>
              <AppText variant="heading" numberOfLines={1} style={{ fontSize: 18 }}>{displayName(user)}</AppText>
              <AppText variant="small" color={colors.textMuted} numberOfLines={1}>{user?.email}</AppText>
            </View>
          </View>

          <SectionLabel title="Hesap" />
          <TextField
            label="Kullanıcı adı"
            value={username}
            onChangeText={(t) => {
              setUsername(t);
              setMsg(null);
            }}
            placeholder="ayse.kaya"
            autoCapitalize="none"
            autoCorrect={false}
            error={invalid}
            returnKeyType="done"
            onSubmitEditing={save}
          />
          {msg ? msg.ok ? <AppText variant="small" color={colors.success}>{msg.text}</AppText> : <ErrorBox message={msg.text} /> : null}
          {changed ? <Button title="Kullanıcı adını kaydet" onPress={save} loading={saving} disabled={!!invalid} /> : null}
          <ListRow icon="lock" label="Şifre değiştir" onPress={() => setSheet('password')} />

          <SectionLabel title="Uygulama" style={{ marginTop: space.sm }} />
          <View style={{ gap: 2 }}>
            <ListRow icon="moon" label="Tema" value={THEME_LABEL[pref]} onPress={() => setSheet('theme')} />
            <ListRow icon="server" label="Sunucu adresi" value={api.baseUrl.replace(/^https?:\/\//, '')} onPress={() => setSheet('server')} />
            <ListRow icon="info" label="Hakkında" onPress={() => setSheet('about')} />
          </View>

          <Button title="Çıkış yap" variant="soft" onPress={() => void signOut()} style={{ marginTop: space.md }} />
        </ScrollView>
      </KeyboardAvoidingView>
      <ThemeSheet visible={sheet === 'theme'} onClose={() => setSheet(null)} />
      <AboutSheet visible={sheet === 'about'} onClose={() => setSheet(null)} />
      <ServerDialog visible={sheet === 'server'} onClose={() => setSheet(null)} />
      <PasswordSheet visible={sheet === 'password'} onClose={() => setSheet(null)} />
    </View>
  );
}

function PasswordSheet({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const { colors } = useTheme();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirm, setConfirm] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  useEffect(() => {
    if (visible) {
      setCurrent('');
      setNext('');
      setConfirm('');
      setError(null);
      setDone(false);
    }
  }, [visible]);

  const weak = next && (next.length < 8 || !/\d/.test(next) || !/[A-Za-zÇĞİÖŞÜçğıöşü]/.test(next)) ? 'En az 8 karakter, bir harf ve bir rakam.' : null;
  const mismatch = confirm && confirm !== next ? 'Şifreler eşleşmiyor.' : null;
  const ready = current && next && confirm && !weak && !mismatch;

  const submit = async () => {
    if (!ready || busy) return;
    setBusy(true);
    setError(null);
    try {
      await endpoints.changePassword(current, next);
      setDone(true);
      setTimeout(onClose, 900);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet visible={visible} onClose={onClose} title="Şifre değiştir" subtitle="Yeni şifre en az 8 karakter olmalı ve harf ile rakam içermeli." showClose>
      <TextField label="Mevcut şifre" value={current} onChangeText={setCurrent} secureTextEntry autoCapitalize="none" icon="lock" />
      <TextField label="Yeni şifre" value={next} onChangeText={setNext} secureTextEntry autoCapitalize="none" icon="key" error={weak} />
      <TextField label="Yeni şifre (tekrar)" value={confirm} onChangeText={setConfirm} secureTextEntry autoCapitalize="none" icon="key" error={mismatch}
        returnKeyType="done" onSubmitEditing={submit} />
      {error ? <ErrorBox message={error} /> : null}
      {done ? <AppText variant="small" color={colors.success}>Şifren güncellendi.</AppText> : null}
      <Button title="Şifreyi güncelle" onPress={submit} loading={busy} disabled={!ready} />
    </Sheet>
  );
}

const styles = StyleSheet.create({
  userCard: { flexDirection: 'row', alignItems: 'center', gap: 14, padding: 18, borderRadius: radius.lg },
});
