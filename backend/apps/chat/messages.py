CANNED = {
    "UNANSWERABLE_REPLY": {
        "en": (
            "I don't have enough information in the shop's knowledge base to answer that. "
            "I'm connecting you with a human teammate who will follow up."
        ),
        "bn": (
            "এই প্রশ্নের উত্তর আমার কাছে থাকা তথ্যে নেই। আমি একজন মানুষের সাথে যুক্ত করছি, "
            "তিনি শীঘ্রই আপনাকে জানাবেন।"
        ),
    },
    "ESCALATION_REPLY": {
        "en": "I can't answer this confidently, so I'm connecting you with a human teammate.",
        "bn": "আমি নিশ্চিত উত্তর দিতে পারছি না, তাই একজন মানুষের সাথে যুক্ত করছি। তিনি শীঘ্রই উত্তর দেবেন।",
    },
    "HUMAN_HANDOFF_REPLY": {
        "en": "Of course — I'm connecting you with a human teammate now. Please hold on a moment.",
        "bn": "অবশ্যই, আমি আপনাকে এখন একজন মানুষের সাথে যুক্ত করছি। একটু অপেক্ষা করুন।",
    },
    "LLM_UNAVAILABLE_REPLY": {
        "en": (
            "The assistant service is unavailable right now. I'm sending your question to a "
            "human teammate."
        ),
        "bn": "এই মুহূর্তে সহকারী সেবাটি সাড়া দিচ্ছে না। আমি একজন মানুষের কাছে আপনার প্রশ্নটি পাঠিয়ে দিচ্ছি।",
    },
    "VERIFICATION_REQUIRED_REPLY": {
        "en": (
            "To view order details, please share the order number and the last 4 digits of the "
            "phone number on the order (or the email address)."
        ),
        "bn": (
            "অর্ডারের তথ্য দেখতে অনুগ্রহ করে অর্ডার নম্বর এবং ফোন নম্বরের শেষ ৪টি সংখ্যা "
            "(অথবা ইমেইল) দিন।"
        ),
    },
    "LOCKOUT_REPLY": {
        "en": (
            "There have been too many failed verification attempts, so I'm connecting you with "
            "a human teammate."
        ),
        "bn": "অনেকবার ভুল যাচাই হয়েছে, তাই আমি একজন মানুষের সাথে যুক্ত করছি।",
    },
}


def canned(key: str, lang: str) -> str:
    entry = CANNED[key]
    if lang in ("bn", "banglish"):
        return entry["bn"]
    return entry["en"]
