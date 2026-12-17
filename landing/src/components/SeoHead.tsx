import { useEffect } from "react";

import { useI18n } from "../lib/i18n";
import { applySeo } from "../lib/seo";

export default function SeoHead() {
  const { lang, content } = useI18n();
  useEffect(() => {
    applySeo(lang, content);
  }, [lang, content]);
  return null;
}
