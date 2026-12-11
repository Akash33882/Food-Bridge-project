import {$, api, send, state, brand, icon, button, link, tr, esc, paint, title, status, empty, icons, number, date,
  select, field, check, submit, toast, formData, bindForm, actionHandler, modal, notice, setTheme, language, go, definition} from "./core.js";
import {diets, donationCard} from "./donations.js";

export const roleNames = {donor:"Food donor",ngo:"NGO / Food receiver",volunteer:"Volunteer",admin:"Administrator"};
const commonLinks = [
  ["history","Donation history","history"],["analytics","Impact analytics","chart-no-axes-combined"],
  ["reviews","Ratings & reviews","star"],["complaints","Help & reports","flag"],["profile","Profile","user-round"],["settings","Settings","settings"]
];
const roleLinks = {
  donor:[["dashboard","Overview","layout-dashboard"],["create","New donation","plus-circle"],["donations","My donations","package"],
    ["requirements","Food requirements","clipboard-list"],["recycling","Food recycling","recycle"]],
  ngo:[["dashboard","Overview","layout-dashboard"],["discover","Discover food","search"],["map","Donation map","map"],
    ["donations","Requests & pickups","package"],["requirements","Food requirements","clipboard-list"],
    ["volunteers","Volunteers","users-round"],["verification","NGO verification","shield-check"]],
  volunteer:[["dashboard","Overview","layout-dashboard"],["donations","Assigned pickups","bike"],["volunteers","Availability","calendar-check"]],
  admin:[["dashboard","Overview","layout-dashboard"],["users","Manage accounts","users-round"],["verification","NGO verification","shield-check"],
    ["donations","Monitor donations","package"],["volunteers","Volunteers","bike"],["cases","Safety & disputes","shield-alert"],
    ["audit","Audit log","list-checks"],["recycling","Food recycling","recycle"],["platform","Platform settings","sliders-horizontal"]]
};
export function permitted(route,role) {
  if (["notifications","donation","print","certificate"].includes(route)) return true;
  if (route === "edit") return role === "donor";
  return [...roleLinks[role],...commonLinks].some(([slug]) => slug === route);
}
export function workspace(route) {
  const active = route === "edit" ? "donations" : route;
  return `<div class="workspace"><aside class="sidebar" id="sidebar"><div class="brand-row">${brand("#/dashboard")}
    <button type="button" class="icon-btn" data-sidebar-toggle aria-label="${tr("Close menu")}">${icon("x")}</button></div>
    <div class="workspace-label">${tr(roleNames[state.user.role])}</div>
    <nav aria-label="${tr("Workspace")}">${[...roleLinks[state.user.role], ...commonLinks].map(([url,name,mark]) =>
      `<a class="navlink" href="#/${url}" ${active === url ? 'aria-current="page"' : ""}>${icon(mark)}${tr(name)}</a>`).join("")}</nav>
    <div class="sidebar-foot">${link("Home","#/","arrow-up-right","ghost")}</div></aside>
    <div><header class="workbar"><div class="actions"><button type="button" class="icon-btn" data-sidebar-toggle aria-controls="sidebar" aria-expanded="false"
      aria-label="${tr("Open menu")}">${icon("menu")}</button><span class="small muted">${tr("Workspace")}</span>
      ${state.user.demo ? '<span class="badge warn">'+tr("Demo")+'</span>' : ""}</div>
      <div class="actions workbar-account"><a class="icon-btn" href="#/notifications" aria-label="${tr("Notifications")}">${icon("bell")}<span class="badge" id="unread" hidden></span></a>
      <a href="#/profile" class="btn ghost workbar-profile" aria-label="${tr("Profile")}">${icon("circle-user-round")}<span>${esc(state.user.name.split(" ")[0])}</span></a>
      ${button("Sign out","logout","log-out")}</div>
    </header><main class="content" id="main" tabindex="-1"><div id="view" aria-live="polite"></div></main></div></div>`;
}
const metric = (name,value,symbol) => `<article class="card metric"><span class="icon-tile">${icon(symbol)}</span><strong>${esc(value)}</strong><span class="small muted">${tr(name)}</span></article>`;
const operations = {
  donor:["Share your surplus food.","Create a listing, respond to organization requests and track your donations.","New donation","#/create","plus"],
  ngo:["Find food for your community.","Browse available donations, publish needs and organize pickups.","Discover food","#/discover","search"],
  volunteer:["Make a difference on the move.","See your assigned pickups and share your availability.","Assigned pickups","#/donations","bike"],
  admin:["Manage the Food Bridge network.","Oversee organizations, food listings and safety cases from one place.","Review verifications","#/verification","shield-check"]
};
export async function dashboard(alive) {
  const user = state.user;
  const [data,list] = await Promise.all([api("/analytics"),api("/donations?limit=3")]);
  if (!alive()) return;
  const [headline,subtitle,cta,href,mark] = operations[user.role];
  const alerts = [];
  if (state.config.announcement) alerts.push(notice(state.config.announcement));
  if (user.role === "ngo" && user.verification?.status !== "Verified") {
    alerts.push(`<div class="notice between"><p>${tr("Organization verification")} · ${status(user.verification?.status || "Pending")}</p>${link("Manage verification","#/verification","shield-check","ghost")}</div>`);
  }
  if (user.role === "volunteer" && user.volunteer?.membership === "Invited") {
    alerts.push(`<div class="notice between"><p>${tr("You have a volunteer invitation.")}</p>${link("View invitation","#/volunteers","mail","ghost")}</div>`);
  }
  paint(`<section class="dashboard-hero"><div class="eyebrow">${icon("leaf")}${tr(roleNames[user.role])}</div>
    <h1>${tr(headline)}</h1><p>${tr(subtitle)}</p><div class="actions">${link(cta,href,mark,"primary")}</div></section>
    ${alerts.join("")}<div class="grid four">
    ${metric("Active donations",number(data.active),"package")}${metric("Completed donations",number(data.completed),"circle-check")}
    ${metric("Estimated meals shared",number(data.estimated_meals),"utensils")}${metric("Kilograms rescued",number(data.kilograms),"leaf")}
    </div><div class="heading between spaced"><h2>${tr(user.role === "volunteer"?"Recent pickups":"Recent donations")}</h2>
    ${link("View all","#/donations","arrow-right","ghost")}</div><div class="grid three">${list.items.map(donationCard).join("") || empty("No recent donations.")}</div>`);
}
export async function analytics(alive) {
  let sequence = 0;
  paint(title("Impact analytics","See the impact recorded through completed donations.",
    link("Download CSV","/api/v1/reports/impact.csv","download"))
    + `<div class="row">${select("Reporting period","period",[["all","All time"],["day","Last 24 hours"],["week","Last 7 days"],["month","Last 30 days"],["year","Last 365 days"]])}</div>
      <div id="metrics" class="spaced"></div>`);
  const refresh = async () => {
    const count = ++sequence;
    const period = $('[name="period"]').value;
    const data = await api("/analytics?period="+period);
    if (!alive() || count !== sequence) return;
    state.charts.forEach(chart => chart.destroy()); state.charts = [];
    $(".heading a").href = "/api/v1/reports/impact.csv?period=" + period;
    $("#metrics").innerHTML = `<div class="grid four">
    ${[["Total donations",data.total,"boxes"],["Completed donations",data.completed,"circle-check"],["Active donations",data.active,"clock"],
    ["Completion rate",data.completion_rate+"%","percent"],["Kilograms rescued",data.kilograms,"leaf"],
    ["Estimated meals shared",data.estimated_meals,"utensils"],["Estimated CO₂e avoided (kg)",data.estimated_co2_kg,"cloud-off"],
    ["Organic waste collected (kg)",data.recycling_kg,"recycle"]].map(([name,value,mark]) => metric(name,typeof value === "number"?number(value):value,mark)).join("")}</div>
    <div class="card spaced">${definition([["Cancelled donations",data.cancelled],["Expired donations",data.expired],
    ["Participating NGOs",data.participating_ngos],["Volunteer contributions",data.volunteer_contributions]])}</div>
    <div class="grid two spaced">
    ${[["month-chart","Completed by month",data.months],["category-chart","Food categories",data.categories],
    ["city-chart","Completed by city",data.cities]].map(([id,label,series]) => `<article class="card"><h3>${tr(label)}</h3>
    ${Object.keys(series).length && window.Chart ? `<div class="chart-area"><canvas id="${id}" aria-hidden="true"></canvas></div>` : ""}
    ${Object.keys(series).length ? definition(Object.entries(series)) : empty("No completed donations in this period.")}</article>`).join("")}</div>
    <p class="notice small spaced">${tr("Meals use confirmed servings. Rescued weight includes only donation records measured in kilograms. The emissions estimate multiplies rescued weight by the configured factor.")} ${number(data.co2_factor)} kg CO₂e/kg.</p>
    ${state.user.role === "donor" || state.user.role === "volunteer" ? link("Contribution certificate","#/certificate","award","ghost") : ""}`;
    if (window.Chart) {
      const foreground = getComputedStyle(document.documentElement).getPropertyValue("--muted");
      for (const [id,series,type] of [["month-chart",data.months,"line"],["category-chart",data.categories,"doughnut"],["city-chart",data.cities,"bar"]]) {
        const canvas = document.getElementById(id);
        if (!canvas) continue;
        state.charts.push(new window.Chart(canvas,{type,data:{labels:Object.keys(series),
          datasets:[{data:Object.values(series),backgroundColor:type==="doughnut"?["#278356","#94ae4d","#d6a246","#4f9a8e","#a76e56"]:"#4b9a66",borderColor:"#4b9a66",tension:.25}]},
          options:{responsive:true,maintainAspectRatio:false,color:foreground,animation:!matchMedia("(prefers-reduced-motion: reduce)").matches,
          plugins:{legend:{display:type==="doughnut",labels:{color:foreground}}},...(type!=="doughnut"?{scales:{x:{ticks:{color:foreground}},y:{beginAtZero:true,ticks:{color:foreground,precision:0}}}}:{})}}));
      }
    }
    icons();
  };
  $('[name="period"]').addEventListener("change",() => refresh().catch(error => toast(error.message,true)));
  await refresh();
}

export async function certificate(alive) {
  const records = await api("/analytics");
  if (!alive()) return;
  if (!records.completed || !["donor","volunteer"].includes(state.user.role)) {
    paint(title("Contribution certificate") + empty("Complete a donation to unlock a contribution certificate.")); return;
  }
  paint(`<article class="card"><div class="eyebrow">${icon("award")} Food Bridge</div><div class="heading spaced"><h1>${tr("Contribution certificate")}</h1></div>
    <h3>${esc(state.user.name)}</h3><p>${tr("Completed donations")}: ${number(records.completed)}</p>
    <p class="muted">${tr("Thank you for contributing to the Food Bridge community.")}</p>
    <div class="actions spaced no-print">${button("Print","print","printer")}</div></article>`);
  actionHandler($("#view"),{print:() => window.print()});
}

export function profile(settingsView, reload) {
  const me = state.user;
  const isOrg = me.role === "ngo" || me.role === "donor";
  const isNgo = me.role === "ngo";
  const userFields = `${field("Full name","name",me.name,"text","required minlength=2 maxlength=120")}${field("Phone","phone",me.phone,"tel","maxlength=14")}
    ${isOrg ? field("Organization name","organization",me.organization,"text",isNgo?"required maxlength=120":"maxlength=120")
      + field("City","city",me.city,"text","maxlength=120")
      + field("Latitude","lat",me.lat,"number","min=-90 max=90 step=any")
      + field("Longitude","lng",me.lng,"number","min=-180 max=180 step=any") : ""}
    ${isNgo ? field("Collection capacity (servings)","capacity",me.capacity,"number","required min=1 max=100000")
      + field("Service radius (km)","service_km",me.service_km,"number","required min=1 max=1000")
      + `<div><strong>${tr("Diet preferences")}</strong>${diets.map((diet,i) => check(diet,"diet_"+i,me.diets?.includes(diet))).join("")}</div>
         <div><strong>${tr("Preferred categories")}</strong>${state.config.categories.map((category,i) => check(category,"category_"+i,me.categories?.includes(category))).join("")}</div>` : ""}`;
  paint(title(settingsView?"Settings":"Your profile",settingsView?"Manage your preferences and account.":me.email)
    + `<div class="card"><form id="profile-form"><div class="fields">${settingsView ? select("Language","language",
        [["en","English"],["kn","ಕನ್ನಡ"],["hi","हिन्दी"]],state.language)
       + select("Theme","theme",[["system","System"],["light","Light"],["dark","Dark"]],localStorage.getItem("fb-theme") || "light")
       + check("Receive optional notifications","notifications",me.notifications) : userFields}</div>
    <div class="actions">${submit("Save changes","check")}</div></form></div>
    ${settingsView ? `<div class="card spaced actions">${button("Sign out","logout","log-out")}
    ${me.role !== "admin" ? button("Delete account","delete-account","trash-2","danger") : ""}</div>` : ""}`);
  bindForm($("#profile-form"),async (data,form) => {
    let options = {name:me.name,phone:me.phone,organization:me.organization || "",city:me.city || "",
      lat:me.lat ?? null,lng:me.lng ?? null,capacity:me.capacity || 100,service_km:me.service_km || 20,
      diets:me.diets || [],categories:me.categories || [],notifications:me.notifications,language:state.language};
    if (settingsView) {
      options.language = data.language; options.notifications = !!data.notifications;
    } else {
      for (const key of ["name","phone","organization","city"]) if (key in data) options[key] = data[key];
      for (const key of ["lat","lng"]) if (key in data) options[key] = data[key] === "" ? null : Number(data[key]);
      if (isNgo) {
        options.capacity = Number(data.capacity); options.service_km = Number(data.service_km);
        options.diets = diets.filter((_,i) => data["diet_"+i]);
        options.categories = state.config.categories.filter((_,i) => data["category_"+i]);
      }
    }
    state.user = await send("/me",options,"PUT");
    if (settingsView) { setTheme(data.theme); await language(data.language); }
    toast("Changes saved."); reload();
  });
  actionHandler($("#view"),{"delete-account":() => modal("Delete account",
    notice("Account deletion permanently removes access and removes profile contact details.","warning")
    + field("Confirm password","password","","password","required autocomplete=current-password"),
    async data => { await send("/me",data,"DELETE"); await send("/auth/logout"); state.user = null; go("/"); },"Delete account")});
}

export async function notificationPage(alive,reload) {
  const notices = await api("/notifications");
  if (!alive()) return;
  paint(title("Notifications",number(notices.unread)+" "+tr("unread"),button("Mark all as read","read-all","check-check"))
    + `<div class="card">${notices.items.map(row => `<article class="list-item"><div><strong>${tr(row.message)}</strong>
      <p class="small muted">${date(row.created_at)}</p></div><div class="actions">${row.donation_id ? link("View donation","#/donation/"+row.donation_id,"arrow-right","ghost") : ""}
      ${row.read_at ? status("Read") : `<button type="button" class="btn outline" data-action="read-one" data-key="${row.id}">${tr("Mark as read")}</button>`}</div></article>`).join("") || empty("You have no notifications.")}</div>`);
  actionHandler($("#view"),{"read-all":async () => {await send("/notifications/read"); reload();},
    "read-one":async node => {await send("/notifications/"+node.dataset.key+"/read"); reload();}});
}
