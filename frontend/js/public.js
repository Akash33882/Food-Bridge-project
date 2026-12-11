import {$, icon, icons, brand, t, tr, esc, link, button, title, field, select, submit, check, notice, state, paint,
  bindForm, send, toast, go, number} from "./core.js";

const steps = [
  ["salad","List surplus food","Add food details, serving counts and a collection window."],
  ["handshake","Match with a verified NGO","An organization requests the food and both parties confirm the agreement."],
  ["bike","Collect and deliver","An assigned volunteer verifies pickup. The receiving NGO confirms delivery."]
];
const faqs = [
  ["Who can donate?","Households, restaurants, supermarkets, caterers, schools and other organizations can register. Use the food requirements and safety declarations when listing food."],
  ["Who can request food?","Only NGOs that an administrator has verified can request a donation. Volunteer pickups are limited to approved members assigned by the NGO."],
  ["How does pickup work?","After both parties accept the agreement, the NGO schedules pickup and assigns a volunteer. The donor shares a one-time code when the volunteer arrives."],
  ["Can I donate expired food?","Expired and unsuitable food must stay out of the edible food workflow. Ask a registered recycling partner about safe organic waste collection."],
  ["Does it work offline?","You can use the core workflow without internet whenever your device can connect to the local server. Map tiles and external directions use the internet."]
];
const faqMarkup = () => faqs.map(([question, answer]) => `<details><summary>${tr(question)}</summary><p>${tr(answer)}</p></details>`).join("");

export function publicShell() {
  return `<header class="topbar"><div class="container topbar-inner">${brand()}<nav class="topnav" aria-label="Main">
    <a href="#/how">${tr("How it works")}</a><a href="#/impact-public">${tr("Our impact")}</a><a href="#/about">${tr("About")}</a></nav>
    <div class="actions">${state.user ? link("Dashboard","#/dashboard","layout-dashboard","primary") :
      link("Sign in","#/login","","ghost") + link("Get started","#/register","arrow-up-right","primary")}
    </div></div></header>
    <main id="main" tabindex="-1"><div id="view"></div></main>
    <footer class="footer"><div class="container footer-content"><div>${brand()}<p class="small muted">${tr("Rescue Food. Reduce Waste. Restore Hope.")}</p></div>
    <nav class="row" aria-label="Footer"><a class="text-link" href="#/help">${tr("Help centre")}</a>
    <a class="text-link" href="#/about">${tr("About")}</a><a class="text-link" href="#/contact">${tr("Contact")}</a><a class="text-link" href="#/privacy">${tr("Privacy")}</a>
    <a class="text-link" href="#/terms">${tr("Terms")}</a></nav>
    <label class="field"><span class="small">${tr("Language")}</span><select id="page-language" aria-label="${tr("Language")}">
      ${[["en","English"],["kn","ಕನ್ನಡ"],["hi","हिन्दी"]].map(([v,l]) => `<option value="${v}" ${state.language===v?"selected":""}>${l}</option>`).join("")}
    </select></label></div></footer>`;
}
export function landing(focus) {
  const target = (role, destination) => state.user && state.user.role === role ? "#/" + destination : state.user ? "#/dashboard" : "#/register/" + role;
  const metrics = [["utensils","Estimated meals shared","estimated_meals"],["leaf","Kilograms rescued","kilograms"],["hand-heart","NGOs reached","participating_ngos"]];
  paint(`<div class="hero"><div class="container hero-layout"><div>
    <div class="eyebrow pill">${icon("leaf")}${tr("A food rescue network for India")}</div>
    <h1>${tr("Good Food Deserves a")} <em>${tr("Second Chance.")}</em></h1>
    <p>${tr("Connect surplus food with communities in need through a smarter, safer and more sustainable donation network.")}</p>
    <div class="actions">${link("Donate Food", target("donor","create"), "arrow-right","primary")}
    ${link("Find Food",target("ngo","discover"),"search")}${link("Join as Volunteer",target("volunteer","dashboard"),"hand-heart","ghost")}</div>
    </div><figure class="hero-media"><img src="/assets/community-kitchen.webp" width="1450" height="1100" fetchpriority="high" alt="${tr("Volunteers packing meals in an Indian community kitchen")}">
    <figcaption class="hero-note"><span class="icon-tile">${icon("heart-handshake")}</span><span><strong>${tr("From surplus to service")}</strong>${tr("Food rescue in action")}</span></figcaption></figure>
    </div></div>
    <section class="container impact-strip" id="public-impact" aria-label="${tr("Live impact")}"><div class="impact-intro">
    <span class="icon-tile">${icon("activity")}</span><div><strong>${tr("Our impact")}</strong><div class="small muted">${tr(state.config.demo ? "Demonstration data" : "Completed donations")}</div></div></div>
    ${metrics.map(([symbol,label,key]) => `<div class="impact-stat">${icon(symbol)}<div><strong data-counter="${Number(state.config[key] || 0)}">${number(state.config[key])}</strong><span class="small muted">${tr(label)}</span></div></div>`).join("")}</section>
    <section class="container block" id="public-how"><div class="section-head"><div class="eyebrow">${icon("route")}${tr("The donation journey")}</div>
    <h2>${tr("How Food Bridge works")}</h2><p class="muted">${tr("From your kitchen to a community table.")}</p></div>
    <div class="grid three">${steps.map(([symbol,name,description]) => `<article class="card feature"><span class="icon-tile">${icon(symbol)}</span><h3>${tr(name)}</h3><p class="muted">${tr(description)}</p></article>`).join("")}</div></section>
    <section class="container dark-band"><div class="eyebrow">${icon("shield-check")}${tr("Safety & trust")}</div>
    <h2>${tr("Care at every handoff.")}</h2><p class="muted">${tr("Verified NGO accounts, documented handling and pickup checks help participants make informed decisions. Food Bridge does not independently certify food safety.")}</p>
    <ol class="lifecycle">${["List","Request","Agree","Schedule","Collect","Deliver","Confirm"].map(word => `<li>${tr(word)}</li>`).join("")}</ol></section>
    <section class="container block"><div class="section-head"><h2>${tr("A place for everyone")}</h2></div><div class="grid three">
    ${[["donor","store","Donors","Share safe surplus and see where it goes.","create"],["ngo","building-2","NGOs","Find nearby food, publish needs and coordinate pickups.","discover"],
      ["volunteer","bike","Volunteers","Take on an assigned pickup and help get food to its destination.","dashboard"]].map(([role,symbol,name,copy,dest]) => `<article class="card feature"><span class="icon-tile">${icon(symbol)}</span><h3>${tr(name)}</h3><p class="muted">${tr(copy)}</p><p>${link("Get started",target(role,dest),"arrow-right","ghost")}</p></article>`).join("")}
    </div></section>
    <section class="container grid two"><article class="card"><h3>${tr("Less food waste, lower emissions")}</h3><p class="muted">${tr("Food Bridge tracks confirmed meals, kilograms rescued and separate organic waste collections.")}</p></article>
    <article class="card"><h3>${tr("Sustainable Development Goals")}</h3><p class="muted">${tr("SDG 2 · Zero Hunger · SDG 12 · Responsible Consumption and Production · SDG 13 · Climate Action")}</p></article></section>
    <section class="container block"><div class="section-head"><h2>${tr("Frequently asked questions")}</h2></div>${faqMarkup()}</section>`);
  if ("IntersectionObserver" in window && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const sections = Array.from(document.querySelectorAll("section.block .feature, .dark-band"));
    const observer = new IntersectionObserver(records => records.forEach(record => {
      if (record.isIntersecting) { record.target.classList.add("entered"); observer.unobserve(record.target); }
    }),{threshold:.1});
    sections.forEach(section => { section.classList.add("scroll-reveal"); observer.observe(section); });
    state.cleanup = () => observer.disconnect();
  }
  if (focus) requestAnimationFrame(() => document.getElementById(focus)?.scrollIntoView());
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
    document.querySelectorAll("[data-counter]").forEach(node => {
      const end = Number(node.dataset.counter), start = performance.now();
      const animate = moment => {
        const fraction = Math.min(1, (moment - start) / 550);
        node.textContent = number(fraction === 1 ? end : Math.floor(end * fraction));
        if (fraction < 1 && node.isConnected) requestAnimationFrame(animate);
      };
      if (end > 0) requestAnimationFrame(animate);
    });
  }
}
const pages = {
  about:["About Food Bridge","Food Bridge connects donors, verified NGOs and volunteers to redistribute suitable surplus food across Indian communities. The platform coordinates discovery, agreements, pickup and reporting.", "Food Bridge was designed around SDG 2, SDG 12 and SDG 13."],
  privacy:["Privacy","Your contact information and exact pickup address are restricted to the authorized donation participants and administrators. NGO verification documents are private.", "You can adjust notification preferences or delete your account in Settings. The system retains the records needed for previously accepted agreements, investigations and audit history."],
  terms:["Terms of use","List food only when you can confirm its suitability, preparation time, storage, packaging and an appropriate expiry. Receiving organizations can decline unsafe food.","Food Bridge helps coordinate donations. It does not certify food safety or remove legal responsibilities. Real-world use requires an appropriate regulatory and food safety review."],
  unauthorized:["Access restricted","Your current role cannot open this page."],
  network:["Connection unavailable","Check that the Food Bridge server is running and that this device can reach its configured address."],
  missing:["Page not found","The link may have changed. Return to Food Bridge to continue."]
};
export function information(route) {
  if (route === "help" || route === "faq") {
    paint(`<div class="container block"><article class="page-hero"><h1>${tr("Help centre")}</h1><p class="muted">${tr("Frequently asked questions")}</p></article><section class="card">${faqMarkup()}</section><div class="spaced">${link("Contact","#/contact","mail")}</div></div>`); return;
  }
  if (route === "contact") {
    paint(`<div class="container"><article class="page-hero"><h1>${tr("Contact & feedback")}</h1>
    <p class="muted">${tr("Send a question, safety concern or feedback to the local Food Bridge administrator.")}</p>
    <div class="actions spaced">${link(state.user ? "Send a report" : "Sign in to contact",state.user?"#/complaints":"#/login","mail","primary")}</div></article></div>`); return;
  }
  const [name,...paragraphs] = pages[route] || pages.missing;
  paint(`<div class="container"><article class="page-hero"><h1>${tr(name)}</h1>
    ${paragraphs.map(p => `<p class="muted">${tr(p)}</p>`).join("")}<div class="actions spaced">
    ${route === "network" ? button("Retry","retry","refresh-cw","primary") : ""}
    ${link("Back to Food Bridge","/#/","arrow-left")}</div></article></div>`);
}
export function authPage(route, parameter, onSignIn) {
  const registration = route === "register", recovery = route === "recovery", resetting = route === "reset";
  const titleText = registration ? "Create your account" : recovery ? "Recover your account" : resetting ? "Set a new password" : "Welcome back";
  const fresh = registration || resetting;
  paint(`<div class="auth-layout"><aside class="auth-cover"><div class="eyebrow">${icon("sprout")}${tr("Food Bridge")}</div><h1>${tr("Good Food Deserves a")} <em>${tr("Second Chance.")}</em></h1><p>${tr("Rescue Food. Reduce Waste. Restore Hope.")}</p></aside>
    <section class="auth-main"><h2>${tr(titleText)}</h2>
    <p class="hint muted">${tr(registration?"Choose how you’ll take part in Food Bridge.":recovery?"Enter the email connected to your account.":resetting?"Choose a password with at least 12 characters.":"Sign in to your Food Bridge workspace.")}</p>
    ${state.config.demo ? notice("Demonstration mode") : ""}
    <form id="auth-form" class="form-stack">
    ${registration ? select("Account type","role",[["donor","Food donor"],["ngo","NGO / Food receiver"],["volunteer","Volunteer"]],parameter || "donor") + field("Full name","name","","text","required minlength=2 maxlength=120 autocomplete=name") : ""}
    ${!resetting ? field("Email address","email","","email","required maxlength=254 autocomplete=email") : ""}
    ${registration ? field("Organization name","organization","","text","maxlength=120 autocomplete=organization") : ""}
    ${route === "login" ? `<div class="password-field">
      <label class="field" for="login-password">${tr("Password")}
        <input id="login-password" name="password" type="password" required maxlength="128" autocomplete="current-password">
      </label>
      <button id="password-visibility" class="btn outline" type="button" aria-controls="login-password" aria-label="${tr("Show password")}">${icon("eye")}${tr("Show")}</button>
    </div>` : fresh ? field("Password","password","","password","required maxlength=128 minlength=12 autocomplete=new-password") : ""}
    ${registration ? check("I agree to the terms and privacy policy.","consent",false,"required") : ""}
    ${submit(registration ? "Create account" : recovery ? "Send recovery link" : resetting ? "Update password" : "Sign in",recovery ? "mail" : "arrow-right")}
    ${recovery ? '<p id="recovery-result" class="notice" role="status" hidden></p>' : ""}
    </form><div class="actions spaced">
    ${route === "login" ? link("Forgot your password?","#/recovery","","ghost") + link("Create an account","#/register","","ghost") :
      link("Back to sign in","#/login","arrow-left","ghost")}</div></section></div>`);
  const form = $("#auth-form");
  const visibility = $("#password-visibility",form);
  if (visibility) visibility.addEventListener("click", () => {
    const password = form.elements.password;
    const showing = password.type === "password";
    password.type = showing ? "text" : "password";
    visibility.setAttribute("aria-label",t(showing ? "Hide password" : "Show password"));
    visibility.innerHTML = icon(showing ? "eye-off" : "eye") + tr(showing ? "Hide" : "Show");
    icons();
  });
  if (registration) {
    const adjust = () => { form.elements.organization.required = form.elements.role.value === "ngo"; };
    form.elements.role.addEventListener("change", adjust);
    adjust();
  }
  bindForm(form, async data => {
    if (registration) data.consent = true;
    if (resetting) data.token = parameter;
    const endpoint = registration ? "register" : recovery ? "recovery" : resetting ? "reset" : "login";
    const recoveryResult = recovery ? $("#recovery-result",form) : null;
    if (recoveryResult) {
      recoveryResult.hidden = true;
      $(".error",form)?.remove();
    }
    const result = await send("/auth/" + endpoint, data);
    if (recoveryResult) {
      recoveryResult.textContent = t(result.message);
      recoveryResult.hidden = false;
      return;
    }
    if (resetting) { toast("Password updated. Sign in again."); go("/login"); return; }
    await onSignIn();
  });
}
