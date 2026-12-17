import type { FaqItem } from "./en";

export const FAQ_EN: FaqItem[] = [
  {
    question: "How does the bot answer in Bangla and English?",
    answer:
      "It detects the language and script of each question. Bangla and Banglish messages get Bangla replies, English gets English, and every answer is grounded in your confirmed knowledge and store data.",
  },
  {
    question: "Can it look up my real orders?",
    answer:
      "Yes. Connect a read-only database user and confirm the table mapping. Customers verify their order number plus the last 4 digits of the phone or email before any order details are shown.",
  },
  {
    question: "What happens when the bot cannot answer?",
    answer:
      "The question is clustered with similar gaps, a ticket is created and your support email is notified. You can turn the cluster into a bilingual FAQ so the bot answers next time.",
  },
  {
    question: "Does it write to my database?",
    answer:
      "Never. Queries run inside a read-only transaction with a statement timeout, and the dashboard warns you if a database user has write privileges.",
  },
  {
    question: "Can I try the widget on my own site?",
    answer:
      "Yes. Each business gets a widget key, an origin allowlist and a one-line embed snippet. Rotate the key any time from settings.",
  },
  {
    question: "Is my data used to train models?",
    answer:
      "No. Your documents, schema and conversations stay in your deployment and are only sent to the LLM provider you configure for answering requests.",
  },
];

export const FAQ_BN: FaqItem[] = [
  {
    question: "বট কীভাবে বাংলা ও ইংরেজিতে উত্তর দেয়?",
    answer:
      "প্রতিটি প্রশ্নের ভাষা ও লিপি শনাক্ত করে। বাংলা ও বাংলিশ প্রশ্নে বাংলায়, ইংরেজিতে ইংরেজিতে উত্তর দেয় এবং প্রতিটি উত্তর আপনার নিশ্চিত নলেজ ও স্টোরের তথ্যের ভিত্তিতে হয়।",
  },
  {
    question: "আমার আসল অর্ডার দেখতে পারবে?",
    answer:
      "হ্যাঁ। একটি রিড-অনলি ডেটাবেস ব্যবহারকারী যুক্ত করে টেবিল ম্যাপিং নিশ্চিত করুন। কোনো অর্ডারের তথ্য দেখানোর আগে গ্রাহক অর্ডার নম্বরের সাথে ফোনের শেষ ৪ সংখ্যা বা ইমেইল যাচাই করেন।",
  },
  {
    question: "বট উত্তর দিতে না পারলে কী হয়?",
    answer:
      "প্রশ্নটি মিলিয়ে গ্যাপ ক্লাস্টারে জমা হয়, টিকিট তৈরি হয় এবং সাপোর্ট ইমেইলে জানানো হয়। সেই ক্লাস্টারকে দ্বিভাষিক FAQ বানালে পরের বার বট উত্তর দেয়।",
  },
  {
    question: "আমার ডেটাবেসে লিখতে পারে?",
    answer:
      "কখনো না। কোয়েরি রিড-অনলি ট্রানজ্যাকশনে ও সময়সীমা মেনে চলে; ডেটাবেস ব্যবহারকারীর লেখার ক্ষমতা থাকলে ড্যাশবোর্ড সতর্ক করে।",
  },
  {
    question: "নিজের সাইটে উইজেট পরীক্ষা করা যাবে?",
    answer:
      "হ্যাঁ। প্রতিটি ব্যবসার জন্য উইজেট কী, অনুমোদিত ডোমেইন তালিকা ও এক লাইনের এমবেড কোড থাকে। সেটিংস থেকে যেকোনো সময় কী বদলানো যায়।",
  },
  {
    question: "আমার তথ্য দিয়ে মডেল ট্রেন হয়?",
    answer:
      "না। আপনার ডকুমেন্ট, স্কিমা ও কথোপকথন আপনার ডিপ্লয়মেন্টেই থাকে; শুধু উত্তর তৈরির সময় আপনার নির্ধারিত LLM প্রদানকারীর কাছে অনুরোধ যায়।",
  },
];
