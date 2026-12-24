import { readFileSync } from 'node:fs'
import { homedir } from 'node:os'
import { join } from 'node:path'

// Mirrors scripts/local_service.py: LOCAL_CREDENTIAL_PATH, else XDG_CONFIG_HOME, else ~/.config.
export function credentialPath(env: NodeJS.ProcessEnv = process.env): string {
  if (env.LOCAL_CREDENTIAL_PATH) return env.LOCAL_CREDENTIAL_PATH
  const config = env.XDG_CONFIG_HOME || join(env.HOME || homedir(), '.config')
  return join(config, 'rental-application', 'local-credential')
}

/** Dev-server only: returns undefined when the file is missing so the backend's 401 surfaces. */
export function proxyHeaders(env: NodeJS.ProcessEnv = process.env): Record<string, string> {
  try {
    const secret = readFileSync(credentialPath(env), 'utf-8').trim()
    return secret ? { 'X-Rental-Local-Credential': secret } : {}
  } catch {
    return {}
  }
}
