import { readFileSync } from "node:fs";
import { join } from "node:path";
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

  const providers: unknown = JSON.parse(contents)?.providerAllowlist;
  if (providers === undefined) return;
  if (!Array.isArray(providers) || !providers.every((id) => typeof id === "string" && id.trim())) {
    throw new Error(`${path}: providerAllowlist must be an array of provider IDs`);
  }
  return new Set(providers);
}

export default function (pi: ExtensionAPI) {
  const allowedProviders = loadAllowlist();
  if (!allowedProviders) return;

  const builtins = builtinProviders().map(({ id }) => id);
  for (const id of builtins) {
    if (!allowedProviders.has(id)) pi.registerProvider(id, emptyCatalog);
  }

  pi.on("session_start", async (_event, { modelRegistry }) => {
    // Other extensions and models.json can add providers during startup.
    const providers = new Set([
      ...builtins,
      ...modelRegistry.getRegisteredProviderIds(),
      ...modelRegistry.getAll().map(({ provider }) => provider),
      ...modelRegistry.getModelsOfType("image").map(({ provider }) => provider),
      ...modelRegistry.getModelsOfType("classifier").map(({ provider }) => provider),
    ]);
    for (const id of providers) {
      if (allowedProviders.has(id)) continue;
      const config = modelRegistry.getRegisteredProviderConfig(id);
      if (config?.refreshModels) {
        // Pi merges overrides; stop the previous refresh hook from restoring models.
        pi.registerProvider(id, { ...emptyCatalog, refreshModels: async () => [] });
      } else if (config?.models?.length !== 0) {
        pi.registerProvider(id, emptyCatalog);
      }
    }
  });
}
