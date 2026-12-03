"""Appels aux fournisseurs d'IA. Anthropic a son propre format ; les autres suivent le format OpenAI."""
import json, logging, urllib.error, urllib.request
from .conf import conf

# code : (nom, adresse, modèle par défaut)
PROVIDERS = {
    "anthropic": ("Anthropic (Claude)", "https://api.anthropic.com/v1/messages", "claude-sonnet-5-5"),
    "gemini": ("Google Gemini", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "gemini-3.5-flash-lite"),
    "groq": ("Groq", "https://api.groq.com/openai/v1/chat/completions", "openai/gpt-oss-120b"),
    "openrouter": ("OpenRouter", "https://openrouter.ai/api/v1/chat/completions", "openrouter/free"),
    "mistral": ("Mistral", "https://api.mistral.ai/v1/chat/completions", "mistral-small-latest"),
    "autre": ("Autre (compatible OpenAI)", "", ""),
}

def key_name(code):
    return f"{code.upper()}_API_KEY"

def model_name(code):
    return f"{code.upper()}_MODEL"

def chain():
    """Fournisseur principal puis secours, seulement ceux qui ont une clé."""
    codes = [conf("AI_PROVIDER", "anthropic"), conf("AI_FALLBACK")]
    return [c for c in dict.fromkeys(codes) if c in PROVIDERS and conf(key_name(c))]

def call(code, prompt):
    """Renvoie le texte. Lève RuntimeError avec un message lisible en cas d'échec."""
    label, url, default = PROVIDERS[code]
    key, model = conf(key_name(code)), conf(model_name(code), default)
    if code == "autre":
        url = conf("AUTRE_API_URL")
        if not url.startswith("https://"):
            raise RuntimeError(f"{label} : l'adresse doit commencer par https://")
    if not key:
        raise RuntimeError(f"{label} : aucune clé enregistrée")
    if not model:
        raise RuntimeError(f"{label} : aucun modèle indiqué")
    data = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    headers = {"content-type": "application/json", "user-agent": "growth-copilot/1.0"}
    if code == "anthropic":
        data["max_tokens"] = 3000
        headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
    else:
        headers["authorization"] = f"Bearer {key}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, json.dumps(data).encode(), headers), timeout=60) as r:
            res = json.load(r)
        if code == "anthropic":
            text = "".join(b.get("text", "") for b in res["content"])
        else:
            text = res["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        why = {400: "requête refusée (clé ou modèle ?)", 401: "clé invalide", 403: "accès refusé",
               404: "modèle ou adresse introuvable", 429: "quota dépassé"}.get(e.code, "erreur du service")
        raise RuntimeError(f"{label} : {why} (code {e.code})") from None
    except Exception:
        raise RuntimeError(f"{label} : pas de réponse exploitable") from None
    if not text:
        raise RuntimeError(f"{label} : réponse vide")
    return text

def ask(prompt):
    for code in chain():
        try:
            return call(code, prompt)
        except RuntimeError as e:
            logging.warning("IA : %s", e)
    return None
