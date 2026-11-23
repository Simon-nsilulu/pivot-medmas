"""Text utilities: prompt loading, robust JSON parsing of model outputs, quote verification."""
import json, os, re, unicodedata

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CACHE = {}


def consigne(nom, **vars):
    """Read prompts/<nom>.txt, substitute {{VAR}}, return the messages [system, user]."""
    if nom not in _CACHE:
        _CACHE[nom] = open(os.path.join(RACINE, "prompts", nom + ".txt"), encoding="utf-8").read()
    t = _CACHE[nom]
    for k, v in vars.items():
        t = t.replace("{{" + k + "}}", str(v))
    restant = re.findall(r"\{\{[A-Z_]+\}\}", t)
    if restant:
        raise ValueError(f"Unsubstituted variables in {nom}: {restant}")
    systeme, utilisateur = t.split("===USER===")
    return [{"role": "system", "content": systeme.strip()}, {"role": "user", "content": utilisateur.strip()}]


_CHOIX = re.compile(r"\s*Answer Choices:.*$", re.S)


def texte_cas(cas):
    """Case text without the trailing 'Answer Choices: (A) ...' block that MedXpertQA embeds in the question.
    The options are given separately to the agents, and quotes must be grounded in the case, not in the options."""
    return _CHOIX.sub("", cas["question"]).strip()


def options_texte(options):
    return "\n".join(f"{k}. {v}" for k, v in options.items())


def norm(s):
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = re.sub(r"[‘’“”`\"']", "", s)
    return re.sub(r"\s+", " ", s).strip()


def dans_le_texte(citation, texte, min_car=4):
    """True if the (normalised) quote appears verbatim in the case text."""
    c = norm(citation).strip(" .,;:")
    return len(c) >= min_car and c in norm(texte)


def extraire_json(texte):
    """First balanced JSON object in the text (tolerates ```json ...``` fences and surrounding text)."""
    if not texte:
        return None
    t = re.sub(r"```(?:json)?", "", texte)
    debut = t.find("{")
    while debut != -1:
        prof, dans_chaine, echap = 0, False, False
        for i in range(debut, len(t)):
            ch = t[i]
            if dans_chaine:
                if echap:
                    echap = False
                elif ch == "\\":
                    echap = True
                elif ch == '"':
                    dans_chaine = False
            elif ch == '"':
                dans_chaine = True
            elif ch == "{":
                prof += 1
            elif ch == "}":
                prof -= 1
                if prof == 0:
                    try:
                        return json.loads(t[debut:i + 1])
                    except json.JSONDecodeError:
                        break
        debut = t.find("{", debut + 1)
    return None


def lettre(valeur, options):
    """Normalise an answer to a valid option letter, otherwise None."""
    if valeur is None:
        return None
    v = str(valeur).strip()
    m = re.match(r"^\(?([A-Za-z])\)?(?:[.):\s]|$)", v)
    if m and m.group(1).upper() in options:
        return m.group(1).upper()
    for k, txt in options.items():  # the model copied the option text instead of the letter
        if norm(v) == norm(txt):
            return k
    return None


def confiance(v):
    try:
        x = float(v)
        return max(0.0, min(100.0, x))
    except (TypeError, ValueError):
        return None
