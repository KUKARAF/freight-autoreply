"""Tiny i18n helper for the static app UI chrome (not for user-authored content).

Keys are the English source string, so the dict doubles as the English fallback:
missing a translation just shows the English text until someone adds it here.
"""

DEFAULT_LANG = "pl"
SUPPORTED = ("pl", "en")

TRANSLATIONS: dict[str, dict[str, str]] = {
    # ---- base / nav
    "Log out": {"pl": "Wyloguj"},
    "Payment": {"pl": "Płatności"},
    "Admin": {"pl": "Admin"},
    "← Back": {"pl": "← Wstecz"},
    # ---- login
    "Log in with SSO": {"pl": "Zaloguj się przez SSO"},
    "Single sign-on is not set up on the server yet.": {
        "pl": "Logowanie SSO nie jest jeszcze ustawione na serwerze."
    },
    "Too many attempts. Try again in 15 minutes.": {"pl": "Za dużo prób. Spróbuj znowu za 15 minut."},
    "Sign-in is unavailable: {e}": {"pl": "Logowanie jest niedostępne: {e}"},
    "That sign-in attempt expired or started in another browser. Try again.": {
        "pl": "Ta próba logowania wygasła albo zaczęła się w innej przeglądarce. Spróbuj jeszcze raz."
    },
    "That sign-in attempt expired. Try again.": {"pl": "Ta próba logowania wygasła. Spróbuj jeszcze raz."},
    "Sign-in was cancelled or refused.": {"pl": "Logowanie zostało odwołane albo odrzucone."},
    "Sign-in failed: {e}": {"pl": "Logowanie nie powiodło się: {e}"},
    "Your account has no access to this app. Ask the administrator.": {
        "pl": "Twoje konto nie ma dostępu do tej aplikacji. Zapytaj administratora."
    },
    # ---- dashboard: header / status
    "Saved.": {"pl": "Zapisano."},
    "That rule no longer exists.": {"pl": "Ta reguła już nie istnieje."},
    "Not saved. {msg}": {"pl": "Nie zapisano. {msg}"},
    "Type a message for the agent.": {"pl": "Wpisz wiadomość dla agenta."},
    "AI is not configured on the server": {"pl": "AI nie jest skonfigurowane na serwerze"},
    "insufficient funds, top up your balance": {"pl": "za mało środków, doładuj konto"},
    "daily AI limit reached": {"pl": "osiągnięto dzienny limit AI"},
    "Type a message to test.": {"pl": "Wpisz wiadomość do testu."},
    "Your account is paused.": {"pl": "Twoje konto jest wstrzymane."},
    # ---- dashboard: try a message
    "Try a message": {"pl": "Przetestuj wiadomość"},
    "Incoming message": {"pl": "Przychodząca wiadomość"},
    "Platform": {"pl": "Platforma"},
    "First message in the chat": {"pl": "Pierwsza wiadomość w czacie"},
    "Test": {"pl": "Testuj"},
    "Uses your saved rules. Nothing is sent to anyone.": {
        "pl": "Używa twoich zapisanych reguł. Nic nikomu nie jest wysyłane."
    },
    "Hello, is this freight still available?": {"pl": "Cześć, czy ten ładunek jest jeszcze dostępny?"},
    "Would be sent automatically": {"pl": "Zostałoby wysłane automatycznie"},
    "Would wait for your approval": {"pl": "Czekałoby na twoją zgodę"},
    "No reply": {"pl": "Brak odpowiedzi"},
    "Why: {source}": {"pl": "Dlaczego: {source}"},
    # ---- dashboard: tabs
    "Rules": {"pl": "Reguły"},
    "Chat": {"pl": "Czat"},
    # ---- dashboard: chat panel
    "Change the rules by typing": {"pl": "Zmieniaj reguły, pisząc"},
    "Tell the agent what to change, add, remove or reorder, or how to update the company "
    'instructions/AI notice below. It can never turn "send automatically" on or off; '
    "do that in the rules list.": {
        "pl": "Napisz agentowi, co zmienić, dodać, usunąć albo przestawić, albo jak zaktualizować "
        "instrukcje firmy / informację o AI poniżej. Nigdy nie włączy ani nie wyłączy "
        '"wysyłaj automatycznie" — to zrób sam na liście reguł.'
    },
    "e.g. also reply in English if someone writes in English": {
        "pl": "np. odpowiadaj też po angielsku, jeśli ktoś pisze po angielsku"
    },
    "Send": {"pl": "Wyślij"},
    # ---- dashboard: rules list
    "Auto-reply rules": {"pl": "Reguły automatycznych odpowiedzi"},
    "What gets sent, and when": {"pl": "Co jest wysyłane i kiedy"},
    "Checked from top to bottom. The first rule that fits the message is the one that's used "
    "— the rest are skipped.": {
        "pl": "Sprawdzane od góry do dołu. Używana jest pierwsza reguła, która pasuje do wiadomości "
        "— reszta jest pomijana."
    },
    "TIMOCOM only": {"pl": "Tylko TIMOCOM"},
    "Trans.eu only": {"pl": "Tylko Trans.eu"},
    "Their first message": {"pl": "Ich pierwsza wiadomość"},
    "Catches every message": {"pl": "Łapie każdą wiadomość"},
    "Catches messages with words like": {"pl": "Łapie wiadomości ze słowami takimi jak"},
    "Reply with": {"pl": "Odpowiedź"},
    "No reply text set yet": {"pl": "Nie ustawiono jeszcze tekstu odpowiedzi"},
    "A reply written on the spot": {"pl": "Odpowiedź napisana na bieżąco"},
    ", matching the message.": {"pl": ", dopasowana do wiadomości."},
    "Nothing gets sent — this one's left for you to answer yourself.": {
        "pl": "Nic nie jest wysyłane — tę wiadomość odpowiadasz sam."
    },
    "No reply, so there's nothing to approve.": {"pl": "Brak odpowiedzi, więc nie ma nic do zatwierdzenia."},
    "Turned off": {"pl": "Wyłączone"},
    "Sends right away": {"pl": "Wysyła od razu"},
    "Waits for your OK": {"pl": "Czeka na twoją zgodę"},
    "Delete this rule": {"pl": "Usuń tę regułę"},
    "Send automatically": {"pl": "Wysyłaj automatycznie"},
    "If not this, check next:": {"pl": "Jeśli nie to, sprawdź dalej:"},
    "If none of the above matched:": {"pl": "Jeśli żadna z powyższych nie zadziałała:"},
    "Applies to every message:": {"pl": "Dotyczy każdej wiadomości:"},
    "Otherwise": {"pl": "W innym przypadku"},
    "Anything else": {"pl": "Wszystko inne"},
    "For every message none of the above cover": {
        "pl": "Dla każdej wiadomości, której nie obejmuje żadna z powyższych"
    },
    # ---- dashboard: AI section
    "AI": {"pl": "AI"},
    "AI replies used today: {used} of {limit}.": {"pl": "Odpowiedzi AI użyte dzisiaj: {used} z {limit}."},
    "Balance: {amount} PLN.": {"pl": "Saldo: {amount} PLN."},
    "AI replies are paused until you {link}.": {"pl": "Odpowiedzi AI są wstrzymane, aż {link}."},
    "top up": {"pl": "doładujesz konto"},
    "AI replies are not configured on the server yet. Rules with your own text work.": {
        "pl": "Odpowiedzi AI nie są jeszcze skonfigurowane na serwerze. Reguły z własnym tekstem działają."
    },
    "About your company and how to answer:": {"pl": "O twojej firmie i jak odpowiadać:"},
    "AI notice added to automatically sent AI replies:": {
        "pl": "Informacja o AI dodawana do automatycznie wysyłanych odpowiedzi AI:"
    },
    "Placeholders for your text: {firstName} {senderName} {company} {loadingCity} {unloadingCity} "
    "(mostly TIMOCOM). If one has no value, the reply waits for approval. "
    "The system cannot check whether a freight is still open, "
    'so be careful with automatic "yes, it is available".': {
        "pl": "Symbole zastępcze do twojego tekstu: {firstName} {senderName} {company} {loadingCity} "
        "{unloadingCity} (głównie TIMOCOM). Jeśli któryś nie ma wartości, odpowiedź czeka na zatwierdzenie. "
        "System nie sprawdza, czy ładunek jest jeszcze aktualny, "
        'więc uważaj z automatycznym "tak, jest dostępny".'
    },
    # ---- dashboard: extension connection
    "Connect the Firefox extension": {"pl": "Połącz rozszerzenie do Firefoksa"},
    "Server address:": {"pl": "Adres serwera:"},
    "Copy your access key now. It is shown only once.": {
        "pl": "Skopiuj teraz swój klucz dostępu. Pokazuje się tylko raz."
    },
    "Current key starts with": {"pl": "Aktualny klucz zaczyna się od"},
    "No access key yet.": {"pl": "Nie masz jeszcze klucza dostępu."},
    "Replace key (the old one stops working)": {"pl": "Wymień klucz (stary przestanie działać)"},
    "Create access key": {"pl": "Utwórz klucz dostępu"},
    # ---- billing
    "Account:": {"pl": "Konto:"},
    "Status:": {"pl": "Status:"},
    "active": {"pl": "aktywne"},
    "payment needed": {"pl": "wymagana płatność"},
    "Balance:": {"pl": "Saldo:"},
    "A {rate} PLN subscription is deducted each month; AI replies also draw from this balance.": {
        "pl": "Co miesiąc odliczana jest subskrypcja {rate} PLN; odpowiedzi AI też są pokrywane z tego salda."
    },
    "Go to payment": {"pl": "Przejdź do płatności"},
    "Online payment is not set up yet. Contact the provider to top up your balance.": {
        "pl": "Płatność online nie jest jeszcze ustawiona. Skontaktuj się z dostawcą, aby doładować konto."
    },
    # ---- admin
    "Email": {"pl": "E-mail"},
    "Status": {"pl": "Status"},
    "Balance": {"pl": "Saldo"},
    "Overdraft": {"pl": "Debet"},
    "Deposit": {"pl": "Doładowanie"},
    "paused": {"pl": "wstrzymane"},
    "allowed": {"pl": "dozwolony"},
    "blocked": {"pl": "zablokowany"},
    "Add": {"pl": "Dodaj"},
    "Block overdraft": {"pl": "Zablokuj debet"},
    "Allow overdraft": {"pl": "Zezwól na debet"},
    "Discounts": {"pl": "Rabaty"},
    "Standard monthly charge is {rate} PLN. Set a different rate per client, or leave blank "
    "to reset to the standard rate.": {
        "pl": "Standardowa miesięczna opłata to {rate} PLN. Ustaw inną stawkę dla klienta "
        "albo zostaw puste, żeby wrócić do standardowej."
    },
    "Monthly rate": {"pl": "Stawka miesięczna"},
    "Set custom rate": {"pl": "Ustaw własną stawkę"},
    "(custom)": {"pl": "(własna)"},
    "(standard)": {"pl": "(standardowa)"},
    "Set": {"pl": "Ustaw"},
}


def t(lang: str, key: str, **kwargs) -> str:
    text = TRANSLATIONS.get(key, {}).get(lang, key)
    if kwargs:
        # str.replace instead of str.format: keys double as user-facing text and contain
        # literal placeholder braces like {firstName} that must survive untouched.
        for name, value in kwargs.items():
            text = text.replace("{" + name + "}", str(value))
    return text
