import re
import unicodedata


COMMAND_ALIASES = {

    # Greetings
    "नमस्ते": "hello",
    "नमस्कार": "hello",

    # Hindi cart commands
    "मेरा कार्ट दिखाओ": "show my cart",
    "मेरा कार्ट दिखाइए": "show my cart",
    "कार्ट दिखाओ": "show my cart",
    "मेरे कार्ट में क्या है": "show my cart",

    # Marathi cart commands
    "माझी कार्ट दाखवा": "show my cart",
    "माझा कार्ट दाखवा": "show my cart",
    "कार्ट दाखवा": "show my cart",
    "माझ्या कार्टमध्ये काय आहे": "show my cart",

    # Hindi price queries
    "कुल कीमत कितनी है": "how much is my total",
    "कुल कितने पैसे हुए": "how much is my total",
    "कितने पैसे देने हैं": "how much is my total",
    "कुल बिल कितना है": "how much is my total",

    # Marathi price queries
    "एकूण किंमत किती आहे": "how much is my total",
    "एकूण किती पैसे झाले": "how much is my total",
    "बिल किती झाले": "how much is my total",
    "एकूण बिल किती आहे": "how much is my total",

    # Clear cart
    "मेरा कार्ट खाली करो": "clear my cart",
    "कार्ट खाली करो": "clear my cart",
    "माझा कार्ट रिकामा करा": "clear my cart",
    "कार्ट रिकामा करा": "clear my cart",

    # Checkout
    "चेकआउट करो": "checkout",
    "चेकआउट करा": "checkout",
    "चेकआउट": "checkout",

    # Hinglish commands
    "mera cart dikhao": "show my cart",
    "majha cart dakhva": "show my cart",
    "cart dikhao": "show my cart",
    "cart dakhva": "show my cart",
    "total kitna hai": "how much is my total",
    "bill kitna hai": "how much is my total",
    "bill kiti zale": "how much is my total",
    "cart khali karo": "clear my cart",
    "cart rikama kara": "clear my cart"
}


CONFIRMATION_ALIASES = {

    # Hindi
    "हाँ": "yes",
    "हां": "yes",
    "जी हाँ": "yes",
    "नहीं": "no",
    "नही": "no",
    "रद्द करो": "cancel",

    # Marathi
    "हो": "yes",
    "होय": "yes",
    "नाही": "no",
    "नको": "no",
    "रद्द करा": "cancel",

    # Romanized
    "haan": "yes",
    "han": "yes",
    "nahi": "no",
    "nahin": "no",
    "ho": "yes",
    "nako": "no"
}


CONFIRMATION_STAGES = {
    "CONFIRM_PRODUCT",
    "ADDED_TO_CART",
    "ASK_CHECKOUT",
    "CHECKOUT_VALIDATED",
    "CONFIRM_VOICE_ORDER",
    "CONFIRM_CLEAR_CART",
    "CONFIRM_VOICE_CART_EDIT"
}


DEVANAGARI_DIGITS = str.maketrans(
    "०१२३४५६७८९",
    "0123456789"
)


def normalize_multilingual_command(
    message: str,
    stage=None
) -> str:

    original = unicodedata.normalize(
        "NFC",
        message
    ).strip()

    text = original.translate(
        DEVANAGARI_DIGITS
    )

    key = re.sub(
        r"\s+",
        " ",
        text.casefold()
    ).strip().rstrip(".?!।")

    if key in COMMAND_ALIASES:

        return COMMAND_ALIASES[key]

    if stage in CONFIRMATION_STAGES:

                # Repeated negative speech recognition output
        # must remain a cancellation command.

        negative_tokens = re.findall(
            r"\w+",
            key
        )

        if (
            negative_tokens
            and all(
                token in {"no", "nope"}
                for token in negative_tokens
            )
        ):

            return "no"

        if key in CONFIRMATION_ALIASES:

            return CONFIRMATION_ALIASES[key]

        if key in {
            "yes",
            "y",
            "no",
            "n",
            "nope",
            "confirm",
            "yes confirm",
            "yes please",
            "no thanks",
            "no thank you",
            "nothing else",
            "cancel",
            "stop",
            "proceed",
            "later",
            "not now",
            "sure"
        }:

            return key

    return text