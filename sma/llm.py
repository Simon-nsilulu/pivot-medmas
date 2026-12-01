"""OpenRouter client with call log, cache, cost tracking and simulated mode.

- The key is read from the OPENROUTER_API_KEY environment variable (never stored in the code).
- Every request is cached (SHA-256 hash of the request): a restart or a replay never pays twice for the same call,
  and the downstream part of a replayed transfer reuses exactly the same upstream messages.
- Every call is written to the JSONL log: case, component, requested model, served model, provider,
  prompt hash, raw response, tokens, cost, latency, timestamp.
- Spending limit: MAX_USD environment variable (default 10). The program stops before exceeding it.
"""
import hashlib, json, os, shutil, time, threading
from . import mock

URL = "https://openrouter.ai/api/v1/chat/completions"
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def charger_modeles(chemin=None):
    """Load config/modeles.json (models M1-M4, role assignment, parameters)."""
    with open(chemin or os.path.join(RACINE, "config", "modeles.json"), encoding="utf-8") as f:
        return json.load(f)


def empreinte(obj):
    """SHA-256 hash of a JSON-serialisable object (keys sorted)."""
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


class BudgetDepasse(Exception):
    """Raised when the spending limit (MAX_USD) is reached."""


class Client:
    def __init__(self, dossier_sortie, simule=False, max_usd=None, config=None, caches_lecture=()):
        self.cfg = config or charger_modeles()
        # v1.19: read-only caches of earlier runs (e.g. PIVOT, E5). A request found there is copied into this run's
        # cache and logged as served from cache, so identical requests are never paid twice across experiments.
        self.caches_lecture = [os.path.join(d, "cache") for d in caches_lecture if d]
        self.simule = simule
        self.max_usd = float(max_usd if max_usd is not None else os.environ.get("MAX_USD", 10))
        self.dossier = dossier_sortie
        self.cache_dir = os.path.join(dossier_sortie, "cache")
        os.makedirs(self.cache_dir, exist_ok=True)
        self.journal = os.path.join(dossier_sortie, "journal_appels.jsonl")
        self.verrou = threading.Lock()
        self.depense = self._depense_deja_faite()
        self.phase = "principal"   # 'rejeu' for study 1: separates the costs in the log
        if not simule and not os.environ.get("OPENROUTER_API_KEY"):
            raise SystemExit("OPENROUTER_API_KEY is not set. Define it in the terminal (see PROCEDURE).")

    def _depense_deja_faite(self):
        """Amount already spent in this output folder (calls actually paid, not served from cache)."""
        total = 0.0
        if os.path.exists(self.journal):
            for l in open(self.journal, encoding="utf-8"):
                try:
                    d = json.loads(l)
                    if not d.get("depuis_cache"):
                        total += d.get("cout", 0.0) or 0.0
                except json.JSONDecodeError:
                    pass
        return total

    def _cout_estime(self, role_modele, pt, ct):
        """Cost estimated from the prices in the config (used only if OpenRouter returns no cost)."""
        m = self.cfg[role_modele]
        return (pt * m["prix_entree"] + ct * m["prix_sortie"]) / 1e6

    def appeler(self, modele, messages, composant, cas_id, max_tokens=700, temperature=None, echantillon=0, meta=None,
                variante=None):
        """modele = 'M1'..'M4'. Returns the response text. echantillon distinguishes the S1 samples.
        variante (v1.17): a label sent in the OpenRouter 'user' field. It does not change the generation but changes
        the cache key, so an identical request can be paid again on purpose (determinism check of study 3).
        With variante=None the request body, and therefore every existing cache entry, is unchanged."""
        p = self.cfg["parametres"]
        corps = {"model": self.cfg[modele]["id"], "messages": messages, "max_tokens": max_tokens,
                 "temperature": p["temperature"] if temperature is None else temperature,
                 "seed": p["seed"] + echantillon, "usage": {"include": True}}
        fournisseur = self.cfg[modele].get("provider") or p.get("provider")   # per-model setting takes precedence
        if fournisseur:
            corps["provider"] = fournisseur
        corps.update(self.cfg[modele].get("extra", {}))   # per-model extra request fields (e.g. reasoning switched off)
        if variante is not None:
            corps["user"] = f"sma-fiab-{variante}"
        if not self.simule and str(self.cfg[modele].get("id", "")).startswith("A_CHOISIR"):
            raise SystemExit(f"Model {modele} is not chosen yet in config/modeles.json (id = A_CHOISIR).")
        cle = empreinte(corps)
        fcache = os.path.join(self.cache_dir, cle[:2], cle + ".json")
        if not os.path.exists(fcache):
            for d in self.caches_lecture:
                f2 = os.path.join(d, cle[:2], cle + ".json")
                if os.path.exists(f2):
                    os.makedirs(os.path.dirname(fcache), exist_ok=True)
                    shutil.copyfile(f2, fcache)
                    break
        if os.path.exists(fcache):
            rep = json.load(open(fcache, encoding="utf-8"))
            self._journaliser(cas_id, composant, modele, corps, cle, rep, depuis_cache=True, meta=meta)
            return rep["texte"]
        if self.depense >= self.max_usd:
            raise BudgetDepasse(f"Spent {self.depense:.4f} $ >= limit {self.max_usd} $")
        t0 = time.time()
        if self.simule:
            rep = mock.repondre(corps, modele)
        else:
            rep = self._requete(corps, modele)
        rep["latence_s"] = round(time.time() - t0, 3)
        os.makedirs(os.path.dirname(fcache), exist_ok=True)
        json.dump(rep, open(fcache, "w", encoding="utf-8"), ensure_ascii=False)
        with self.verrou:
            self.depense += rep.get("cout", 0.0) or 0.0
        self._journaliser(cas_id, composant, modele, corps, cle, rep, depuis_cache=False, meta=meta)
        return rep["texte"]

    def _requete(self, corps, modele, essais=5):
        """HTTP request with retries (429 and 5xx errors, network failures) and exponential back-off."""
        import requests
        entetes = {"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"], "Content-Type": "application/json",
                   "X-Title": "sma-fiab (PhD thesis, research use)"}
        derniere = None
        for i in range(essais):
            try:
                r = requests.post(URL, headers=entetes, json=corps, timeout=120)
                if r.status_code in (429, 500, 502, 503, 504):
                    derniere = f"HTTP {r.status_code}: {r.text[:200]}"
                    time.sleep(2 ** i + 1)
                    continue
                r.raise_for_status()
                d = r.json()
                if "choices" not in d:
                    derniere = str(d)[:300]
                    time.sleep(2 ** i + 1)
                    continue
                u = d.get("usage", {}) or {}
                pt, ct = u.get("prompt_tokens", 0), u.get("completion_tokens", 0)
                cout = u.get("cost")
                return {"texte": d["choices"][0]["message"].get("content") or "",
                        "modele_servi": d.get("model"), "fournisseur": d.get("provider"),
                        "jetons_entree": pt, "jetons_sortie": ct,
                        "cout": float(cout) if cout is not None else self._cout_estime(modele, pt, ct),
                        "cout_source": "openrouter" if cout is not None else "estime_prix_config",
                        "fin": d["choices"][0].get("finish_reason"), "id_generation": d.get("id")}
            except Exception as e:  # network error or HTTP error
                derniere = repr(e)
                time.sleep(2 ** i + 1)
        raise RuntimeError(f"Call failed after {essais} attempts: {derniere}")

    def _journaliser(self, cas_id, composant, modele, corps, cle, rep, depuis_cache, meta):
        """Append one line to the call log. Raw responses are never modified."""
        ligne = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "phase": self.phase, "cas": cas_id, "composant": composant,
                 "role_modele": modele, "modele_demande": corps["model"], "modele_servi": rep.get("modele_servi"),
                 "fournisseur": rep.get("fournisseur"), "empreinte_requete": cle,
                 "empreinte_consigne": empreinte(corps["messages"][0]["content"]) if corps["messages"] else None,
                 "temperature": corps["temperature"], "jetons_entree": rep.get("jetons_entree"),
                 "jetons_sortie": rep.get("jetons_sortie"), "cout": 0.0 if depuis_cache else rep.get("cout", 0.0),
                 "cout_source": rep.get("cout_source"), "latence_s": rep.get("latence_s"), "fin": rep.get("fin"),
                 "depuis_cache": depuis_cache, "reponse_brute": rep.get("texte"), "meta": meta or {}}
        with self.verrou:
            with open(self.journal, "a", encoding="utf-8") as f:
                f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
