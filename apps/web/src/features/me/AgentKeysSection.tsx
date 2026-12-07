import { Bot, Check, Copy, Plus, Trash2 } from 'lucide-react';
import { useState, type FormEvent } from 'react';

import {
  useApiKeys,
  useCreateApiKey,
  useRevokeApiKey,
  type ApiKey,
  type KeyExpiry,
  type NewApiKey,
} from '../../api/apiKeys';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { Segmented } from '../../components/Segmented';
import { TextField } from '../../components/TextField';
import { useI18n } from '../../i18n/context';
import { formatDay, formatMoment } from '../../i18n/formatDay';
import { AGENT_CLIENTS, setupSnippet, type AgentClient } from './agentSetup';
import styles from './Me.module.css';

type Expiry = '30' | '90' | '365' | 'never';
const EXPIRIES: Expiry[] = ['30', '90', '365', 'never'];

function toDays(expiry: Expiry): KeyExpiry {
  return expiry === 'never' ? null : (Number(expiry) as KeyExpiry);
}

function CopyButton({ text, label }: { text: string; label: string }) {
  const { t } = useI18n();
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    await navigator.clipboard.writeText(text);
    setCopied(true);
  };
  return (
    <Button variant="ghost" icon={copied ? Check : Copy} onClick={() => void copy()}>
      {copied ? t('agents_copied') : label}
    </Button>
  );
}

function KeyRow({ apiKey }: { apiKey: ApiKey }) {
  const { t, lang } = useI18n();
  const revoke = useRevokeApiKey();
  const [confirming, setConfirming] = useState(false);
  const used = apiKey.last_used_at
    ? t('agents_last_used', { when: formatMoment(lang, apiKey.last_used_at) })
    : t('agents_never_used');
  const expires = apiKey.expires_at
    ? t('agents_expires', { when: formatDay(lang, apiKey.expires_at.slice(0, 10)) })
    : t('agents_no_expiry');
  return (
    <li className={styles.agentKey}>
      <div className={styles.agentKeyText}>
        <span>{apiKey.name}</span>
        <small>
          {apiKey.can_write ? t('agents_read_write') : t('agents_read_only')} · …{apiKey.hint}
        </small>
        <small>
          {used} · {expires}
        </small>
      </div>
      {confirming ? (
        <div
          className={styles.agentConfirm}
          role="group"
          aria-label={t('agents_revoke_named', { name: apiKey.name })}
        >
          <p>{t('agents_revoke_confirm', { name: apiKey.name })}</p>
          <Button variant="ghost" onClick={() => setConfirming(false)}>
            {t('agents_cancel')}
          </Button>
          <button
            type="button"
            className={styles.destroy}
            disabled={revoke.isPending}
            onClick={() => revoke.mutate(apiKey.id)}
          >
            {t('agents_revoke')}
          </button>
          <FormError error={revoke.error} />
        </div>
      ) : (
        <button
          type="button"
          className={styles.gymAction}
          aria-label={t('agents_revoke_named', { name: apiKey.name })}
          onClick={() => setConfirming(true)}
        >
          <Trash2 size={18} aria-hidden="true" />
        </button>
      )}
    </li>
  );
}

function NewKeyForm(props: { onCreated: (key: NewApiKey) => void; onCancel: () => void }) {
  const { t } = useI18n();
  const create = useCreateApiKey();
  const [name, setName] = useState('');
  const [canWrite, setCanWrite] = useState(true);
  const [expiry, setExpiry] = useState<Expiry>('90');
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const body = { name: name.trim(), can_write: canWrite, expires_in_days: toDays(expiry) };
    create.mutate(body, { onSuccess: props.onCreated });
  };
  return (
    <form className={styles.agentForm} onSubmit={submit}>
      <TextField
        label={t('agents_name')}
        hint={t('agents_name_hint')}
        maxLength={40}
        required
        value={name}
        onChange={(e) => setName(e.target.value)}
      />
      <label className={styles.switch}>
        <input type="checkbox" checked={canWrite} onChange={(e) => setCanWrite(e.target.checked)} />
        <span>{t('agents_can_write')}</span>
      </label>
      <div>
        <p>{t('agents_expiry')}</p>
        <Segmented
          label={t('agents_expiry')}
          value={expiry}
          onChange={setExpiry}
          options={EXPIRIES.map((value) => ({ value, label: t(`agents_expiry_${value}`) }))}
        />
      </div>
      <FormError error={create.error} />
      <div className={styles.pictureActions}>
        <Button type="submit" icon={Plus} disabled={!name.trim() || create.isPending}>
          {t('agents_create')}
        </Button>
        <Button variant="ghost" onClick={props.onCancel}>
          {t('agents_cancel')}
        </Button>
      </div>
    </form>
  );
}

function NewKeyReveal({ created, onDone }: { created: NewApiKey; onDone: () => void }) {
  const { t } = useI18n();
  const [client, setClient] = useState<AgentClient>('claude');
  const origin = window.location.origin;
  const snippet = setupSnippet(client, origin, created.token);
  return (
    <div className={styles.agentReveal}>
      <h4>{t('agents_token_title')}</h4>
      <p>{t('agents_token_hint')}</p>
      <code className={styles.agentToken}>{created.token}</code>
      <CopyButton text={created.token} label={t('agents_copy_key')} />
      <h4>{t('agents_setup')}</h4>
      <Segmented
        label={t('agents_setup')}
        value={client}
        onChange={setClient}
        options={AGENT_CLIENTS.map((value) => ({ value, label: t(`agents_setup_${value}`) }))}
      />
      <p>
        {t(`agents_setup_${client}_hint`, { mcp: `${origin}/api/mcp`, docs: `${origin}/api/docs` })}
      </p>
      <pre className={styles.agentSnippet}>
        <code>{snippet}</code>
      </pre>
      <CopyButton key={client} text={snippet} label={t('agents_copy')} />
      <p>{t('agents_try')}</p>
      <p>{t('agents_warning')}</p>
      <Button wide onClick={onDone}>
        {t('agents_done')}
      </Button>
    </div>
  );
}

/** Personal API keys for AI agents: make one, connect an agent with it, revoke it. */
export function AgentKeysSection() {
  const { t } = useI18n();
  const keys = useApiKeys().data ?? [];
  const [step, setStep] = useState<'list' | 'new' | NewApiKey>('list');
  return (
    <div>
      <h3 className={styles.iconTitle}>
        <Bot size={18} aria-hidden="true" />
        {t('agents_title')}
      </h3>
      <p>{t('agents_hint')}</p>
      {typeof step === 'object' && <NewKeyReveal created={step} onDone={() => setStep('list')} />}
      {keys.length > 0 && (
        <ul className={styles.gyms}>
          {keys.map((apiKey) => (
            <KeyRow key={apiKey.id} apiKey={apiKey} />
          ))}
        </ul>
      )}
      {step === 'new' && <NewKeyForm onCreated={setStep} onCancel={() => setStep('list')} />}
      {step === 'list' && (
        <div className={styles.gymAdd}>
          <Button variant="ghost" icon={Plus} onClick={() => setStep('new')}>
            {t('agents_new')}
          </Button>
        </div>
      )}
    </div>
  );
}
