export type AgentClient = 'claude' | 'codex' | 'gemini' | 'http';

export const AGENT_CLIENTS: AgentClient[] = ['claude', 'codex', 'gemini', 'http'];

/** What to paste into each agent to connect it, with this site's address and the new key. */
export function setupSnippet(client: AgentClient, origin: string, token: string): string {
  const mcp = `${origin}/api/mcp`;
  switch (client) {
    case 'claude':
      return `claude mcp add --transport http gymbros ${mcp} --header "Authorization: Bearer ${token}"`;
    case 'codex':
      return [
        '# ~/.codex/config.toml',
        '[mcp_servers.gymbros]',
        `url = "${mcp}"`,
        'bearer_token_env_var = "GYMBROS_API_KEY"',
        '',
        '# then, in your shell:',
        `export GYMBROS_API_KEY="${token}"`,
      ].join('\n');
    case 'gemini':
      return JSON.stringify(
        {
          mcpServers: {
            gymbros: { httpUrl: mcp, headers: { Authorization: `Bearer ${token}` } },
          },
        },
        null,
        2,
      );
    case 'http':
      return `curl -H "Authorization: Bearer ${token}" ${origin}/api/agent/me`;
  }
}
