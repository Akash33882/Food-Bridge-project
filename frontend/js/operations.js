import {$, api, send, state, tr, esc, paint, title, status, field, select, check, submit, button, link, empty, notice,
  actionHandler, modal, toast, date, indianDate, indianInput, number, bindForm, definition, icon} from "./core.js";
import {diets} from "./donations.js";
import {roleNames} from "./workspace.js";

const keyed = (label,action,key,variant = "outline") =>
  `<button type="button" class="btn ${variant}" data-action="${action}" data-key="${esc(key)}">${tr(label)}</button>`;
const table = (headers, rows) => rows.length ? `<div class="table-wrap"><table><thead><tr>${headers.map(name=>`<th scope="col">${tr(name)}</th>`).join("")}</tr></thead>
   <tbody>${rows.map(row => `<tr>${row.map(cell=>`<td>${cell}</td>`).join("")}</tr>`).join("")}</tbody></table></div>` : empty("No records yet.");
const updated = () => toast("Changes saved.");
const save = (path,data,reload,method="POST") => send(path,data,method).then(() => {updated(); reload();});
const controls = (label,action="new") => button(label,action,"plus","primary");

export async function requirements(alive,reload) {
  const items = await api("/requirements");
  if (!alive()) return;
  const manage = state.user.role === "ngo" && state.user.verification?.status === "Verified";
  paint(title("Food requirements","Find active requests for food around your community.",manage?controls("Publish requirement"):"")
  + `<div class="grid three">${items.map(row => `<article class="card"><div class="between">${status(row.status)}${status(row.urgency)}</div>
    <h3 class="spaced">${esc(row.title)}</h3><p class="muted">${esc(row.organization)} · ${esc(row.city)}</p>
    ${definition([["Servings",number(row.servings)],["Food type",tr(row.diet || "Any")],["Category",row.category || tr("Any")],["Needed by",date(row.deadline)]])}
    <p>${esc(row.notes)}</p>${manage && row.status === "Active" ? `<div class="actions spaced">${keyed("Edit","edit",row.id)}${keyed("Fulfilled","fulfil",row.id)}${keyed("Cancel","cancel",row.id)}</div>` : ""}</article>`).join("") || empty("No food requirements are listed.")}</div>`);
  const edit = (row = {}) => modal(row.id?"Edit requirement":"Publish requirement",`<div class="fields">
    ${field("Title","title",row.title,"text","required minlength=2 maxlength=120")}${field("Servings","servings",row.servings,"number","required min=1 max=100000")}
    ${select("Category","category",[["","Any"],...state.config.categories],row.category)}
    ${select("Food type","diet",[["","Any"],...diets],row.diet)}${field("City","city",row.city || state.user.city,"text","required minlength=2 maxlength=120")}
    ${field("Delivery deadline (IST)","deadline",indianInput(row.deadline),"datetime-local","required")}
    ${select("Urgency","urgency",["Routine","Urgent","Critical"],row.urgency || "Routine")}
    ${field("Notes","notes",row.notes,"textarea","maxlength=2000")}</div>`, data => save("/requirements"+(row.id?"/"+row.id:""),
    {...data,servings:Number(data.servings),deadline:indianDate(data.deadline)},reload,row.id?"PUT":"POST"),row.id?"Save changes":"Publish requirement");
  actionHandler($("#view"),{new:() => edit(),edit:node => edit(items.find(row=>row.id===+node.dataset.key)),
    fulfil:node => save("/requirements/"+node.dataset.key+"/status",{status:"Fulfilled"},reload),
    cancel:node => save("/requirements/"+node.dataset.key+"/status",{status:"Cancelled"},reload)});
}

export async function volunteers(alive,reload) {
  if (state.user.role === "volunteer") {
    const row = state.user.volunteer;
    paint(title("Availability","Let your organization know when you are available for assignments.")
      + `<div class="card"><h3>${tr("Organization membership")}</h3><div class="spaced">${status(row.membership)} ${esc(row.organization)}</div>
      <div class="actions spaced">${row.membership === "Invited" ? button("Accept invitation","accept","check","primary")+button("Decline invitation","reject","x") : ""}
      ${row.membership === "Approved" ? button("Leave organization","remove","user-round-minus") : ""}</div></div>
      <form class="card spaced" id="availability">${check("Available for pickups","available",row.available)}${submit("Save availability","check")}</form>`);
    const membership = action => save("/volunteers/"+state.user.id+"/membership",{action},reload);
    actionHandler($("#view"),{accept:()=>membership("accept"),reject:()=>membership("reject"),remove:()=>membership("remove")});
    bindForm($("#availability"),data => save("/volunteers/availability",{available:!!data.available},reload));
    return;
  }
  const items = await api("/volunteers");
  if (!alive()) return;
  const invite = state.user.role === "ngo" && state.user.verification?.status === "Verified";
  paint(title("Volunteer management","Manage volunteer invitations and pickup availability.",invite?controls("Invite volunteer","invite"):"")
    + `<div class="card">${table(["Volunteer","Organization","Membership","Availability","Actions"],items.map(row=>[
      esc(row.name),esc(row.organization),status(row.membership),tr(row.available?"Available":"Unavailable"),
      row.ngo_id ? keyed("Remove","remove",row.user_id,"danger") : ""
    ]))}</div>`);
  actionHandler($("#view"),{invite:()=>modal("Invite volunteer",field("Volunteer email","email","","email","required maxlength=254"),
    data => save("/volunteers/invite",data,reload),"Send invitation"),
    remove:node => modal("Remove volunteer",notice("Confirm this action to continue."),() => save("/volunteers/"+node.dataset.key+"/membership",{action:"remove"},reload),"Remove")});
}

export async function verification(alive,reload) {
  if (state.user.role === "ngo") {
    const row = state.user.verification;
    paint(title("NGO verification","Submit your organization documents for administrator review.")
      + `<section class="card"><div class="between"><h3>${esc(row.organization)}</h3>${status(row.status)}</div>
      <p class="muted spaced">${esc(row.notes)}</p>
      ${row.has_document ? link("Download submitted document","/api/v1/verification/"+row.ngo_id+"/document","download") : ""}
      ${["Pending","Rejected"].includes(row.status) ? `<form id="document-form" class="spaced">
       <label class="field">${tr("Verification document")}<input type="file" name="file" required accept="application/pdf,image/jpeg,image/png,image/webp"></label>
       <p class="small muted">${tr("PDF or image up to 8 MB. Images have a 5 MB limit.")}</p>${submit("Submit document","upload")}</form>` : ""}</section>`);
    const form = $("#document-form");
    if (form) bindForm(form,(_,node) => save("/verification/document",new FormData(node),reload));
    return;
  }
  const rows = await api("/admin/verifications");
  if (!alive()) return;
  paint(title("NGO verification","Review private documents and verification status.")
    + `<div class="card">${table(["Organization","Status","Notes","Document","Action"],rows.map(row=>[
      esc(row.organization),status(row.status),esc(row.notes),row.has_document?
        link("Download","/api/v1/verification/"+row.ngo_id+"/document","download","ghost"):"—",
      keyed("Review","review",row.ngo_id)]))}</div>`);
  actionHandler($("#view"),{review:node => {
    const row = rows.find(entry=>entry.ngo_id===+node.dataset.key);
    modal("Review organization",select("Status","status",["Pending","Verified","Rejected","Suspended"],row.status)
      + field("Review notes","notes",row.notes,"textarea","maxlength=2000"),
      data => save("/admin/verifications/"+row.ngo_id,data,reload,"PUT"),"Save decision");
  }});
}

export async function recycling(alive,reload) {
  const [partners,items] = await Promise.all([api("/recyclers"),api("/recycling")]);
  if (!alive()) return;
  const admin = state.user.role === "admin";
  paint(title("Food recycling","Arrange organic waste collection through a recycling partner.",
    admin ? controls("Add recycling partner","partner") : partners.length ? controls("New recycling request","new") : "")
    + notice("Organic waste collections are separate from edible food donations.","warning")
    + `<section class="card"><h3>${tr("Recycling requests")}</h3>${table(["Partner","Waste","Weight (kg)","Status","Collection time","Actions"],items.map(row=>[
      esc(row.recycler),esc(row.description),number(row.kilograms),status(row.status),date(row.scheduled_at),
      row.status === "Requested" ? keyed("Schedule","schedule",row.id)+keyed("Cancel","cancel",row.id) :
      row.status === "Scheduled" ? keyed("Confirm collection","collect",row.id)+keyed("Cancel","cancel",row.id) : ""
    ]))}</section><section class="card spaced"><h3>${tr("Recycling partners")}</h3>
    ${table(["Name","Facility","City","Contact","Actions"],partners.map(row=>[esc(row.name),tr(row.kind),esc(row.city),esc(row.contact),
      admin?keyed("Edit","edit-partner",row.id):""]))}</section>`);
  const edit = (row = {}) => modal(row.id?"Edit recycling partner":"Add recycling partner",
    field("Name","name",row.name,"text","required minlength=2 maxlength=120")+
    select("Facility type","kind",["Composting","Organic collection","Biogas"],row.kind)+
    field("City","city",row.city,"text","required minlength=2 maxlength=120")+
    field("Contact","contact",row.contact,"text","required minlength=2 maxlength=120")+
    check("Available","active",row.active ?? true),data => save("/recyclers"+(row.id?"/"+row.id:""),{...data,active:!!data.active},reload,row.id?"PUT":"POST"));
  const update = (key,status,scheduled_at) => save("/recycling/"+key+"/status",{status,scheduled_at},reload);
  actionHandler($("#view"),{
    partner:()=>edit(),"edit-partner":node=>edit(partners.find(row=>row.id===+node.dataset.key)),
    new:()=>modal("New recycling request",select("Partner","recycler_id",partners.map(row=>[row.id,row.name+" · "+row.city]))
      + field("Organic waste description","description","","textarea","required minlength=3 maxlength=2000")
      + field("Weight (kg)","kilograms","","number","required min=0.01 max=100000 step=any"),
      data=>save("/recycling",{recycler_id:Number(data.recycler_id),description:data.description,kilograms:Number(data.kilograms)},reload),"Send request"),
    schedule:node=>modal("Schedule collection",field("Collection time (IST)","scheduled_at","","datetime-local","required"),
      data=>update(node.dataset.key,"Scheduled",indianDate(data.scheduled_at)),"Schedule"),
    collect:node=>modal("Confirm collection",notice("Confirm that the recycling partner collected the recorded organic waste."),
      ()=>update(node.dataset.key,"Collected"),"Confirm collection"),
    cancel:node=>modal("Cancel recycling request",notice("Confirm this action to continue."),()=>update(node.dataset.key,"Cancelled"),"Cancel request")
  });
}

export async function feedback(route,alive,reload) {
  const reviews = route === "reviews";
  const rows = await api(reviews?"/reviews":"/complaints");
  if (!alive()) return;
  paint(title(reviews?"Ratings & reviews":"Help & reports",reviews?"View feedback from completed donations.":"Send a report to the local Food Bridge administrator.",
    reviews ? "" : controls("Send a report","report"))
    + `<div class="card">${reviews ? table(["Donation","From","To","Rating","Feedback","Actions"],rows.map(row=>[
      link("#"+row.donation_id,"#/donation/"+row.donation_id,"","ghost"),esc(row.author),esc(row.target),
      `<span aria-label="${row.stars} / 5">${"★".repeat(row.stars)}${"☆".repeat(5-row.stars)}</span>`,esc(row.comment),keyed("Report","flag",row.id)
    ])) : table(["Subject","Description","Status","Resolution","Created"],rows.map(row=>[
      esc(row.subject),esc(row.message),status(row.status),esc(row.resolution),date(row.created_at)
    ]))}</div>`);
  const report = (review_id = null) => modal("Send a report",
    field("Subject","subject",review_id ? "Review report" : "","text","required minlength=3 maxlength=120")+
    field("Description","message","","textarea","required minlength=3 maxlength=2000"),
    async data=>{await send("/complaints",{...data,review_id});toast("Report sent.");if(!reviews) reload();},"Send report");
  actionHandler($("#view"),{report:()=>report(),flag:node=>report(+node.dataset.key)});
}

export async function accounts(alive,reload) {
  let term = "", offset = 0, sequence = 0, debounce;
  paint(title("Manage accounts","Review platform members and suspend or reactivate accounts.")
    + `<form id="users-search" class="filters">${field("Search accounts","q","","search","maxlength=100")}</form><div class="card" id="user-table"></div>`);
  let records = [];
  const load = async () => {
    const call = ++sequence;
    records = await api("/admin/users?"+new URLSearchParams({q:term,offset}));
    if (!alive() || call !== sequence) return;
    $("#user-table").innerHTML = table(["Name","Email address","Account type","Status","Actions"],records.map(row=>[
      esc(row.name),esc(row.email),tr(roleNames[row.role]),status(row.deleted?"Deleted":row.active?"Active":"Suspended"),
      row.role==="admin"||row.deleted?"":keyed(row.active?"Suspend":"Activate","account",row.id,row.active?"danger":"outline")
    ])) + `<div class="actions spaced">${offset?button("Previous","previous","chevron-left"):""}${records.length===50?button("Next","next","chevron-right"):""}</div>`;
    window.lucide?.createIcons();
  };
  const form = $("#users-search");
  form.addEventListener("submit",event=>event.preventDefault());
  form.addEventListener("input",()=>{clearTimeout(debounce); debounce=setTimeout(()=>{term=form.elements.q.value;offset=0;load().catch(error=>toast(error.message,true));},250);});
  state.cleanup=()=>clearTimeout(debounce);
  actionHandler($("#view"),{account:node=>{
    const row=records.find(item=>item.id===+node.dataset.key);
    modal(row.active?"Suspend account":"Activate account",`<p>${esc(row.name)}</p>`,
      ()=>save("/admin/users/"+row.id,{active:!row.active},load,"PUT"),row.active?"Suspend":"Activate");
  },previous:()=>{offset=Math.max(0,offset-50);return load();},next:()=>{offset+=50;return load();}});
  await load();
}

export async function cases(alive,reload) {
  const [safety,complaints] = await Promise.all([api("/admin/safety"),api("/complaints")]);
  if (!alive()) return;
  const render = (records,kind) => table(["Case","Donation","Status","Resolution","Action"],records.map(row=>[
    esc(row.reason || row.subject+": "+row.message),row.donation_id?link("#"+row.donation_id,"#/donation/"+row.donation_id,"","ghost"):"—",
    status(row.status),esc(row.resolution),keyed("Review",kind,row.id)
  ]));
  paint(title("Safety & disputes","Investigate food safety incidents, complaints and review reports.")
    + `<section class="card"><h3>${tr("Food safety incidents")}</h3>${render(safety,"safety")}</section>
    <section class="card spaced"><h3>${tr("Complaints and disputes")}</h3>${render(complaints,"complaint")}</section>`);
  function update(kind,node) {
    const row = (kind==="safety"?safety:complaints).find(entry=>entry.id===+node.dataset.key);
    modal("Review case",select("Status","status",["Open","Investigating","Resolved","Dismissed"],row.status)
      +field("Resolution","resolution",row.resolution,"textarea","maxlength=2000")
      +(row.review_id?check("Hide reported review","hide_review",false):""),
      data=>save("/admin/cases/"+kind+"/"+row.id,{...data,hide_review:!!data.hide_review},reload,"PUT"),"Save decision");
  }
  actionHandler($("#view"),{safety:node=>update("safety",node),complaint:node=>update("complaint",node)});
}

export async function auditLog(alive) {
  let offset=0;
  paint(title("Audit log","Review recorded activities and unusual authentication events.")
    + `<div class="row">${check("Authentication and verification failures only","suspicious",false)}</div><div id="audit-table" class="spaced card"></div>`);
  const update=async()=>{
    const rows=await api("/admin/audit?suspicious="+$('[name="suspicious"]').checked+"&offset="+offset);
    if(!alive())return;
    $("#audit-table").innerHTML=table(["Time","Action","Actor ID","Record","Details"],rows.map(row=>[
      date(row.created_at),esc(row.action.replace(/_/g," ")),esc(row.actor_id ?? "System"),esc(row.subject),esc(JSON.stringify(row.details))
    ])) + `<div class="actions spaced">${offset?button("Previous","previous","chevron-left"):""}${rows.length===100?button("Next","next","chevron-right"):""}</div>`;
    window.lucide?.createIcons();
  };
  $('[name="suspicious"]').addEventListener("change",()=>{offset=0;update().catch(error=>toast(error.message,true));});
  actionHandler($("#view"),{previous:()=>{offset=Math.max(0,offset-100);return update();},next:()=>{offset+=100;return update();}});
  await update();
}

export async function platform(alive,reload) {
  const [settings,health,backups]=await Promise.all([api("/admin/settings"),api("/admin/health"),api("/admin/backups")]);
  if(!alive())return;
  const weights=Object.entries(settings.matching_weights);
  paint(title("Platform settings","Configure matching, food categories and platform-wide notices.")
    + `<div class="grid two"><section class="card"><h3>${tr("Platform settings")}</h3><form id="platform-form" class="form-stack spaced">
    ${field("Food categories (one per line)","categories",settings.categories.join("\n"),"textarea","required")}
    ${field("Announcement","announcement",settings.announcement,"textarea","maxlength=2000")}
    ${field("CO₂e factor (kg per saved kg)","co2_factor",settings.co2_factor,"number","required min=0 max=100 step=any")}
    ${field("Expiry warning (minutes)","expiry_warning_minutes",settings.expiry_warning_minutes,"number","required min=5 max=1440")}
    <fieldset><legend>${tr("Matching weights")}</legend><div class="fields">${weights.map(([name,value])=>field(name,"weight_"+name,value,"number","required min=0 max=100")).join("")}</div></fieldset>
    ${submit("Save settings","check")}</form></section><div class="stack">
    <section class="card"><h3>${tr("System health")}</h3>${definition([["Service",health.status],["Database",health.sqlite_check],
      ["Schema version",health.schema_version],...Object.entries(health.users).map(([key,value])=>[roleNames[key],value])])}</section>
    <section class="card"><div class="between"><h3>${tr("Database backups")}</h3>${button("Create backup","backup","database-backup")}</div>
    <p class="small muted spaced">${tr("Restore local backups with the operator command while the server is stopped.")}</p>
    <div class="stack">${backups.map(name=>link(name,"/api/v1/admin/backups/"+encodeURIComponent(name),"download","ghost")).join("") || empty("No backups yet.")}</div></section></div></div>`);
  bindForm($("#platform-form"),data=>save("/admin/settings",{categories:data.categories.split("\n").map(line=>line.trim()).filter(Boolean),
    announcement:data.announcement,co2_factor:Number(data.co2_factor),expiry_warning_minutes:Number(data.expiry_warning_minutes),
    matching_weights:Object.fromEntries(weights.map(([name])=>[name,Number(data["weight_"+name])]))},reload,"PUT"));
  actionHandler($("#view"),{backup:()=>save("/admin/backups",undefined,reload)});
}
