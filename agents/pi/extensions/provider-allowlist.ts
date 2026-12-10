import { readFileSync } from "node:fs";
import { join, posix } from "node:path";
import type { Provider } from "@earendil-works/pi-ai";
import { builtinProviders } from "@earendil-works/pi-ai/providers/all";
import { getAgentDir, type ExtensionAPI } from "@earendil-works/pi-coding-agent";

const emptyCatalog = { models: [] };

function loadAllowlist(): Set<string> | undefined {
  // Read user settings before Pi resolves the startup model.
  const path = join(getAgentDir(), "settings.json");
  let contents: string;
  try {
    contents = readFileSync(path, "utf8");
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return;
    throw error;
  }

  const entries: unknown = JSON.parse(contents)?.providerAllowlist;
  if (entries === undefined) return;
  if (!Array.isArray(entries) || !entries.every((entry) => typeof entry === "string" && entry.trim())) {
    throw new Error(`${path}: providerAllowlist must be an array of provider IDs or provider/model patterns`);
  }
  return new Set(entries.map((entry) => entry.trim()));
}

function restrictModels(provider: Provider, patterns: string[]): Provider {
  const matches = ({ id }: { id: string }) =>
    patterns.some((pattern) => id === pattern || posix.matchesGlob(id, pattern));
  const filterAllModels = provider.filterAllModels?.bind(provider);
  return {
    ...provider,
    getModels: () => provider.getModels().filter(matches),
    getAllModels: () => (provider.getAllModels?.() ?? provider.getModels()).filter(matches),
    // Pi can add models.json entries on top of this provider's catalog.
    filterModels: (models, credential) => (provider.filterModels?.(models, credential) ?? models).filter(matches),
    filterAllModels: filterAllModels && ((models, credential) => filterAllModels(models, credential).filter(matches)),
  };
}

export default function (pi: ExtensionAPI) {
  const allowlist = loadAllowlist();
  if (!allowlist) return;

  const modelPatterns = (id: string) => {
    const prefix = `${id}/`;
    return [...allowlist].filter((entry) => entry.startsWith(prefix)).map((entry) => entry.slice(prefix.length));
  };
  const restricted = new WeakSet<Provider>();
  const registerRestricted = (provider: Provider, patterns: string[]) => {
    const filtered = restrictModels(provider, patterns);
    restricted.add(filtered);
    pi.registerProvider(filtered);
  };
  const builtins = builtinProviders();
  for (const provider of builtins) {
    const { id } = provider;
    if (allowlist.has(id)) continue;
    const patterns = modelPatterns(id);
    if (patterns.length) {
      registerRestricted(provider, patterns);
    } else {
      pi.registerProvider(id, emptyCatalog);
    }
  }

  pi.on("session_start", async (_event, { modelRegistry }) => {
    // Other extensions and models.json can add providers during startup.
    const providers = new Set([
      ...builtins.map(({ id }) => id),
      ...modelRegistry.getRegisteredProviderIds(),
      ...modelRegistry.getAll().map(({ provider }) => provider),
      ...modelRegistry.getModelsOfType("image").map(({ provider }) => provider),
      ...modelRegistry.getModelsOfType("classifier").map(({ provider }) => provider),
    ]);
    let changed = false;
    for (const id of providers) {
      if (allowlist.has(id)) continue;
      const patterns = modelPatterns(id);
      if (patterns.length) {
        const provider = modelRegistry.getProvider(id);
        const registered = modelRegistry.getRegisteredNativeProvider(id);
        if (provider && (!registered || !restricted.has(registered))) {
          registerRestricted(provider, patterns);
          changed = true;
        }
        continue;
      }
      const config = modelRegistry.getRegisteredProviderConfig(id);
      if (config?.refreshModels) {
        // Pi merges overrides; stop the previous refresh hook from restoring models.
        pi.registerProvider(id, { ...emptyCatalog, refreshModels: async () => [] });
        changed = true;
      } else if (config?.models?.length !== 0) {
        pi.registerProvider(id, emptyCatalog);
        changed = true;
      }
    }
    if (changed) await modelRegistry.refresh({ allowNetwork: false });
  });
}
