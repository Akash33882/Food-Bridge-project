import {$, all, api, send, state, paint, icons, icon, tr, esc, link, button, title, language, setTheme, loading, toast, go, countdowns, notice} from "./core.js";
import {authPage, information, landing, publicShell} from "./public.js";
import {workspace, permitted, dashboard, analytics, profile, notificationPage, certificate} from "./workspace.js";
import {donationsPage, donationForm, donationView} from "./donations.js";
import {requirements, volunteers, verification, recycling, feedback, accounts, cases, auditLog, platform} from "./operations.js";

const publicRoutes = new Set(["","about","contact","help","faq","privacy","terms","unauthorized","network","missing","how","impact-public"]);
const authRoutes = new Set(["login","register","recovery","reset"]);
const protectedRoutes = new Set(["dashboard","analytics","profile","settings","notifications","certificate","donations","discover","history","map",
  "create","edit","donation","requirements","volunteers","verification","recycling","reviews","complaints","users","cases","audit","platform"]);
let socket, pollTimer, reconnectTimer, authLost = false, previousNotice = 0;
let sessionGeneration = 0;

function unread(data) {
  const badge = $("#unread");
  if (badge) {
    badge.hidden = !data.unread;
    badge.textContent = String(data.unread);
    badge.setAttribute("aria-label",data.unread+" "+tr("unread"));
  }
  if (data.items.length && previousNotice && data.items[0].id > previousNotice && document.visibilityState === "visible") {
    toast(data.items[0].message);
  }
  if (data.items.length) previousNotice = Math.max(previousNotice,data.items[0].id);
}
async function poll() {
  const user = state.user;
  if (!user) return;
  try {
    const data = await api("/notifications");
    if (state.user === user) unread(data);
  }
  catch (error) {
    if (state.user === user && error.status === 401) {
      sessionGeneration++;
      stopLive(); state.user = null; authLost = true; go("/login");
    }
  }
}
function stopLive() {
  clearTimeout(reconnectTimer); clearInterval(pollTimer);
  reconnectTimer = pollTimer = null;
  if (socket) { socket.onclose = socket.onmessage = null; socket.close(); socket = null; }
  previousNotice = 0;
}
function live() {
  if (!state.user || socket) return;
  if (!pollTimer) pollTimer = setInterval(() => { if (!socket || socket.readyState !== 1) poll(); },20000);
  try {
    socket = new WebSocket((location.protocol==="https:"?"wss://":"ws://")+location.host+"/api/v1/notifications/live");
  } catch { return; }
  socket.onmessage = event => { try { unread(JSON.parse(event.data)); } catch {} };
  socket.onclose = () => {
    socket = null;
    poll();
    if (state.user) reconnectTimer = setTimeout(live,15000);
  };
}
async function loadSession() {
  const generation = sessionGeneration;
  try {
    const user = await api("/me");
    if (sessionGeneration === generation) state.user = user;
  } catch (error) {
    if (sessionGeneration !== generation) return;
    if (error.status !== 401 && error.status !== 0) throw error;
    state.user = null;
  }
}
function closeSidebar() {
  $("#sidebar")?.classList.remove("open");
  all("[data-sidebar-toggle][aria-expanded]").forEach(node=>node.setAttribute("aria-expanded","false"));
}
function showRouteError(error) {
  if (error.status === 401) {
    state.user=null; authLost=true; stopLive(); go("/login"); return;
  }
  const message = error.status === 403 ? "Access restricted" : error.status === 404 ? "Page not found" :
    error.status === 0 ? "Connection unavailable" : "Something went wrong";
  paint(title(message, error.message) + button("Retry","retry","refresh-cw") + link("Home","#/","home","ghost"));
}
function currentRoute() {
  if (location.pathname !== "/" && !location.hash) return ["missing"];
  return (location.hash.replace(/^#\/?/,"").split("?")[0] || "").split("/").map(part => {
    try { return decodeURIComponent(part); } catch { return part; }
  });
}
async function route() {
  const generation = ++state.generation;
  const alive = () => state.generation === generation;
  const [slug, parameter] = currentRoute();
  const refresh = async () => {
    try { await loadSession(); state.config=await api("/public"); }
    catch (error) { if (error.status !== 0) toast(error.message,true); }
    route();
  };
  if (state.map) { state.map.remove(); state.map = null; }
  state.charts.forEach(chart=>chart.destroy()); state.charts=[];
  if (state.cleanup) { state.cleanup(); state.cleanup = null; }
  $("#modal").close();
  state.route = slug;
  const authenticated = protectedRoutes.has(slug) && state.user;
  $("#app").innerHTML = authenticated ? workspace(slug) : publicShell();
  scrollTo(0,0);
  icons();
  if (publicRoutes.has(slug) || !protectedRoutes.has(slug) && !authRoutes.has(slug)) {
    if (["","how","impact-public"].includes(slug)) landing(slug === "how"?"public-how":slug==="impact-public"?"public-impact":"");
    else information(slug);
    return;
  }
  if (authRoutes.has(slug)) {
    authPage(slug, parameter,async () => {
      await loadSession();
      if (state.user) {
        await language(state.user.language);
        live(); go("/dashboard");
      } else toast("Sign-in was not completed.",true);
    });
    if (authLost) { toast("Your session has expired. Sign in again.",true); authLost=false; }
    return;
  }
  if (!authenticated) {
    go("/login"); return;
  }
  if (!permitted(slug,state.user.role)) { showRouteError(Object.assign(new Error("Your role cannot open this page."),{status:403})); return; }
  live();
  poll();
  paint(loading());
  try {
    if (slug === "dashboard") await dashboard(alive);
    else if (slug === "analytics") await analytics(alive);
    else if (slug === "certificate") await certificate(alive);
    else if (slug === "profile" || slug === "settings") profile(slug === "settings",refresh);
    else if (slug === "notifications") await notificationPage(alive,refresh);
    else if (["donations","discover","history","map"].includes(slug)) await donationsPage(slug,alive);
    else if (slug === "create" || slug === "edit") await donationForm(slug==="edit"?validId(parameter):null,alive);
    else if (slug === "donation") await donationView(validId(parameter),alive,refresh);
    else if (slug === "requirements") await requirements(alive,refresh);
    else if (slug === "volunteers") await volunteers(alive,refresh);
    else if (slug === "verification") await verification(alive,refresh);
    else if (slug === "recycling") await recycling(alive,refresh);
    else if (slug === "reviews" || slug === "complaints") await feedback(slug,alive,refresh);
    else if (slug === "users") await accounts(alive,refresh);
    else if (slug === "cases") await cases(alive,refresh);
    else if (slug === "audit") await auditLog(alive);
    else if (slug === "platform") await platform(alive,refresh);
  } catch (error) { if (alive()) showRouteError(error); }
}
function validId(value) {
  const id=Number(value);
  if (!Number.isSafeInteger(id) || id <= 0) throw Object.assign(new Error("Donation was not found."),{status:404});
  return id;
}
document.addEventListener("click",async event=>{
  const trigger=event.target.closest("button, a");
  if(!trigger)return;
  if(trigger.id==="skip-link"){event.preventDefault();$("#main")?.focus();return;}
  if(trigger.hasAttribute("data-sidebar-toggle")){
    const panel=$("#sidebar");
    const open=panel?.classList.toggle("open");
    all("[data-sidebar-toggle][aria-expanded]").forEach(node=>node.setAttribute("aria-expanded",String(!!open)));
    if(open) $("nav a",panel)?.focus();
    return;
  }
  if(trigger.closest(".sidebar") && trigger.tagName==="A") closeSidebar();
  if(trigger.dataset.action==="close-modal") $("#modal").close();
  if(trigger.dataset.action==="retry") { if(state.route==="network") location.reload(); else route(); }
  if(trigger.dataset.action==="logout"){
    trigger.disabled = true;
    try {
      await send("/auth/logout");
      sessionGeneration++;
      stopLive(); state.user = null; authLost = false;
      toast("Signed out."); go("/login");
    } catch(error) { toast(error.message,true); }
    finally { trigger.disabled = false; }
  }
});
document.addEventListener("keydown",event=>{if(event.key==="Escape")closeSidebar();});
document.addEventListener("change",async event=>{
  if(event.target.id==="page-language"){await language(event.target.value);route();}
});
window.addEventListener("hashchange",route);
setInterval(countdowns,3000);
setTheme(localStorage.getItem("fb-theme") || "light");
await language(state.language);
try {
  const [configuration] = await Promise.all([api("/public"),loadSession()]);
  state.config=configuration;
  if(state.user)await language(state.user.language);
} catch(error) {
  if(error.status===0) history.replaceState(null,"","#/network");
  toast(error.message,true);
}
route();
