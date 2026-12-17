import Nav from "./components/Nav";
import SeoHead from "./components/SeoHead";
import Footer from "./components/Footer";
import Hero from "./components/Hero";
import HowItWorks from "./sections/HowItWorks";
import Capabilities from "./sections/Capabilities";
import TrustSecurity from "./sections/TrustSecurity";
import PricingSection from "./sections/PricingSection";
import FAQSection from "./sections/FAQSection";
import BookDemoSection from "./sections/BookDemoSection";
import { I18nProvider } from "./lib/i18n";

export default function App() {
  return (
    <I18nProvider>
      <SeoHead />
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-2 focus:z-50 focus:rounded-control focus:bg-primary focus:px-4 focus:py-2 focus:text-primary-ink"
      >
        Skip to content
      </a>
      <Nav />
      <main id="main">
        <Hero />
        <HowItWorks />
        <Capabilities />
        <TrustSecurity />
        <PricingSection />
        <FAQSection />
        <BookDemoSection />
      </main>
      <Footer />
    </I18nProvider>
  );
}
