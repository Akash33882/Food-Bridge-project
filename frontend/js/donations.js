import {$, all, api, send, go, state, tr, esc, paint, title, field, select, check, button, link, submit, status, empty,
  icon, icons, date, number, countdowns, indianInput, indianDate, formData, bindForm, notice, toast, modal,
  definition, actionHandler, showError} from "./core.js";
import {drawDonationMap} from "./donation-map.js";

export const diets = ["Vegetarian","Non-vegetarian","Vegan"];
const live = ["AVAILABLE","REQUESTED","ACCEPTED","AGREEMENT_CONFIRMED","PICKUP_SCHEDULED","VOLUNTEER_ASSIGNED"];
const allocated = live.slice(2);
const done = ["COMPLETED","CANCELLED","EXPIRED","REJECTED","DISPUTED"];
const imageUrl = id => "/api/v1/donations/images/" + Number(id);

export function donationCard(item) {
  const match = item.match;
  return `<article class="card listing-card">
  ${item.image_ids?.[0] ? `<img class="listing-photo" loading="lazy" src="${imageUrl(item.image_ids[0])}" alt="${esc(item.name)}">` : `<div class="photo-placeholder" aria-hidden="true">${icon("cooking-pot")}</div>`}
  <div class="between">${status(item.status)}<span class="small muted">${esc(item.city)}</span></div>
  <h3>${esc(item.name || tr("Untitled draft"))}</h3>
  <div class="small muted">${esc(item.category)} · ${number(item.servings)} ${tr("servings")} · ${tr(item.food_type || "Food")}</div>
  ${item.description ? `<p class="small">${esc(item.description.slice(0,180))}</p>` : ""}
  ${live.includes(item.status) && item.expires_at ? `<span class="timer small" data-expiry="${esc(item.expires_at)}"></span>` : ""}
  ${match ? `<p><strong>${number(match.score)}% ${tr("match")}</strong> ${match.distance_km === null ? "" : " · " + number(match.distance_km) + " km"}</p>
  <p class="small muted">${match.explanations.map(tr).join(" · ")}</p>` : ""}
  <div class="actions">${link("View donation","#/donation/"+item.id,"arrow-right","ghost")}</div></article>`;
}

export async function donationsPage(mode, alive) {
  const discovering = mode === "discover" || mode === "map";
  let offset = 0, requestSequence = 0, timer, mapView = mode === "map";
  const isDonor = state.user.role === "donor";
  const statuses = mode === "history" ? done : ["DRAFT", ...live, "PICKED_UP", "DELIVERED", ...done];
  const statusFilters = [["","All statuses"], ...statuses.map(value => {
    const label = value.toLowerCase().replace(/_/g," ");
    return [value,label.charAt(0).toUpperCase() + label.slice(1)];
  })];
  const label = discovering ? "Discover food" : mode === "history" ? "Donation history" :
    state.user.role === "volunteer" ? "Assigned pickups" : "Manage donations";
  paint(title(label, discovering ? "Find available food and see how it fits your organization." :
    "Open a donation to see its progress and available actions.",
    isDonor ? link("New donation","#/create","plus","primary") : "")
    + `<form class="filters" id="search-donations">
      ${field("Search","q","","search","placeholder='Food or city' maxlength=100")}
      ${field("City","city","","text","maxlength=120")}${select("Food type","food_type",[["","All diets"],...diets])}
      ${discovering ? select("Sort by","sort",[["expiry","Expiring soon"],["match","Best match"],["new","Most recent"]]) :
        select("Status","status",statusFilters)}
    </form><div class="actions">${discovering ? button("Show map","toggle-map","map") : ""}${link("Donation history","#/history","history","ghost")}</div>
    <div id="map-region" hidden>
    <p class="notice spaced" id="map-warning" role="status" hidden>${tr("Street maps are unavailable. Use the coordinate grid and donation list to find listings.")}</p>
    <div id="food-map" class="map" aria-label="${tr("Approximate donation locations")}"></div>
    <p class="small muted">${tr("Map pins show approximate locations. You can also use the donation cards below.")}</p></div>
    <div id="listings" class="grid three spaced" aria-live="polite"></div><div class="actions spaced" id="list-pages"></div>`);
  const form = $("#search-donations");
  const refresh = async () => {
    const sequence = ++requestSequence;
    const query = new URLSearchParams({...formData(form), scope: discovering ? "discover" : mode,offset});
    const result = await api("/donations?" + query.toString());
    if (!alive() || requestSequence !== sequence) return;
    $("#listings").innerHTML = result.items.map(donationCard).join("") || empty("No donations match this view.");
    $("#list-pages").innerHTML = (offset ? button("Previous","previous","chevron-left") : "") + (result.more ? button("Next","next","chevron-right") : "");
    $("#map-region").hidden = !mapView;
    if (state.map && !mapView) { state.map.remove(); state.map = null; }
    if (mapView) {
      drawDonationMap($("#food-map"),$("#map-warning"),{items:result.items, profile:state.user});
    }
    const switcher = $('[data-action="toggle-map"]');
    if (switcher) switcher.innerHTML = icon(mapView ? "list" : "map") + tr(mapView ? "Hide map" : "Show map");
    icons(); countdowns();
  };
  const safeRefresh = () => refresh().catch(error => toast(error.message,true));
  form.addEventListener("submit", event => { event.preventDefault(); offset = 0; safeRefresh(); });
  form.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(() => { offset = 0; safeRefresh(); },250); });
  state.cleanup = () => clearTimeout(timer);
  actionHandler($("#view"),{"toggle-map":() => { mapView = !mapView; return refresh(); },
    next:() => { offset += 24; return refresh(); },previous:() => { offset = Math.max(0,offset-24); return refresh(); }});
  await refresh();
}

function picker(form) {
  let pickupMap;
  const getLocation = () => {
    if (!navigator.geolocation) { toast("This device cannot share its location.",true); return; }
    navigator.geolocation.getCurrentPosition(position => {
      if (!form.isConnected) return;
      const {latitude, longitude} = position.coords;
      setCoordinates(latitude,longitude);
      pickupMap?.setPin([latitude,longitude],true);
    },
      () => toast("Location is unavailable. Enter it manually or select it on the map.",true),{timeout:10000});
  };
  function setCoordinates(lat,lng) {
    form.elements.lat.value = Number(lat).toFixed(6);
    form.elements.lng.value = Number(lng).toFixed(6);
  }
  actionHandler(form,{geolocate:getLocation,"choose-map":() => {
    const region = $("#form-map-region");
    region.hidden = !region.hidden;
    if (!region.hidden) {
      const {lat,lng} = form.elements;
      const selected = lat.value && lng.value && lat.validity.valid && lng.validity.valid ? [Number(lat.value),Number(lng.value)] : null;
      pickupMap = drawDonationMap($("#form-map"),$("#map-warning"),{selected, onPick:setCoordinates});
    } else {
      if (state.map) state.map.remove();
      pickupMap = state.map = null;
    }
  }});
}
function donationPayload(form,publish) {
  const data = formData(form);
  delete data.images;
  delete data.safety_policy_consent;
  for (const key of ["prepared_at","expires_at","pickup_start","pickup_end"]) data[key] = indianDate(data[key]);
  for (const key of ["quantity","servings"]) data[key] = Number(data[key] || 0);
  for (const key of ["lat","lng"]) data[key] = data[key] ? Number(data[key]) : null;
  for (const key of ["sealed","protected_storage","declaration"]) data[key] = !!data[key];
  data.publish = publish;
  return data;
}
export async function donationForm(id, alive) {
  const item = id ? await api("/donations/" + id) : {};
  if (!alive()) return;
  const policy = !id || item.status === "DRAFT" ? await api("/donations/safety-policy") : null;
  if (!alive()) return;
  const f = (label,key,type = "text",atts = "") => field(label,key,type === "datetime-local" ? indianInput(item[key]) : item[key],type,atts);
  const stepNames = ["Food details","Pickup details","Safety details","Review"];
  paint(title(id ? "Edit donation" : "Create donation","Save a draft whenever you need to finish later.")
  + `<div class="card"><ol class="steps">${stepNames.map((name,index) => `<li data-step-tab="${index}">${tr(name)}</li>`).join("")}</ol>
    <form id="donation-form" novalidate>
    <fieldset data-step="0"><legend>${tr("Food details")}</legend><div class="fields">
    ${f("Food name","name","text","maxlength=120")}${select("Category","category",[["","Select category"],...state.config.categories],item.category)}
    ${f("Description","description","textarea","maxlength=2000")}
    ${f("Quantity","quantity","number","min=0 max=100000 step=any")}${select("Unit","unit",["kg","trays","boxes","items","litres"],item.unit || "kg")}
    ${f("Estimated servings","servings","number","min=0 max=100000 step=1")}${select("Food type","food_type",[["","Select diet"],...diets],item.food_type)}
    ${f("Ingredients","ingredients","textarea","maxlength=2000")}${f("Allergens","allergens","textarea","maxlength=2000")}
    ${f("Prepared at (IST)","prepared_at","datetime-local")}${f("Expires at (IST)","expires_at","datetime-local")}
    <label class="field wide">${tr("Food images")}<input name="images" type="file" multiple accept="image/jpeg,image/png,image/webp"></label>
    <div class="wide preview" id="previews">${(item.image_ids || []).map(mid => `<div data-existing-image="${mid}"><img src="${imageUrl(mid)}" alt="${tr("Food image")}"><button class="btn ghost" type="button" data-action="delete-image" data-key="${mid}">${tr("Remove")}</button></div>`).join("")}</div>
    </div></fieldset>
    <fieldset data-step="1" hidden><legend>${tr("Pickup details")}</legend><div class="fields">
    ${f("City","city","text","maxlength=120")}${f("PIN code","postcode","text","inputmode=numeric pattern='[1-9][0-9]{5}' maxlength=6")}
    ${f("Pickup address","address","textarea","maxlength=500")}${f("Latitude","lat","number","min=-90 max=90 step=any")}${f("Longitude","lng","number","min=-180 max=180 step=any")}
    <div class="actions wide">${button("Use my location","geolocate","locate-fixed")}${button("Choose on map","choose-map","map-pin")}</div>
    <div id="form-map-region" class="wide" hidden>
      <p class="small muted">${tr("Select a point to fill the pickup coordinates. You can also use your device location.")}</p>
      <p class="notice warning" id="map-warning" role="status" hidden>${tr("Street maps are unavailable. You can still use your location or enter the address and coordinates manually.")}</p>
      <div class="map" id="form-map" aria-label="${tr("Choose pickup location")}"></div>
    </div>
    ${f("Pickup from (IST)","pickup_start","datetime-local")}${f("Pickup until (IST)","pickup_end","datetime-local")}
    ${f("Contact person","contact","text","maxlength=120")}${f("Contact number","phone","tel","maxlength=14 placeholder='+91 9876543210'")}
    ${f("Pickup instructions","instructions","textarea","maxlength=2000")}</div></fieldset>
    <fieldset data-step="2" hidden><legend>${tr("Safety details")}</legend>
    ${notice("Food Bridge does not independently certify food safety. If you cannot confirm the food’s condition, keep this listing as a draft.","warning")}
    <div class="fields">${f("Storage conditions","storage","textarea","maxlength=2000")}${f("Packaging details","packaging","textarea","maxlength=2000")}
    ${f("Temperature (if applicable)","temperature","text","maxlength=60")}
    ${check("Food is sealed or securely covered.", "sealed",item.sealed)}
    ${check("Food has been stored safely and protected from contamination.","protected_storage",item.protected_storage)}
    ${check("I confirm the food details, allergens and timing are accurate.","declaration",item.declaration)}</div></fieldset>
    <fieldset data-step="3" hidden><legend>${tr("Review your donation")}</legend><div id="donation-review"></div>
    ${policy ? `<section class="notice" aria-labelledby="donor-safety-policy">
      <h3 id="donor-safety-policy">${tr(policy.title)}</h3>
      <p class="small muted">${tr("Version")} ${esc(policy.version)}</p>
      <ul>${policy.terms.map(term => `<li>${tr(term)}</li>`).join("")}</ul>
      ${check("I have read and accept the donor food safety agreement.","safety_policy_consent",false,"required")}
    </section>` : ""}</fieldset>
    <div class="actions">${button("Back","step-back","arrow-left")}${button("Next","step-next","arrow-right","primary")}
    ${item.status && item.status !== "DRAFT" ? "" : button("Save draft","save-draft","save")}
    <span id="final-submit" hidden>${submit(item.status === "AVAILABLE"?"Save changes":"Publish donation","check")}</span></div>
    </form></div>`);
  const form = $("#donation-form");
  picker(form);
  let current = 0, rowId = id;
  const jump = (step, focus = false) => {
    current = Math.max(0,Math.min(3,step));
    all("[data-step]",form).forEach(element => { element.hidden = +element.dataset.step !== current; });
    all("[data-step-tab]").forEach(element => {
      element.classList.toggle("active", +element.dataset.stepTab <= current);
      if (+element.dataset.stepTab === current) element.setAttribute("aria-current","step");
      else element.removeAttribute("aria-current");
    });
    $('[data-action="step-back"]',form).hidden = current === 0;
    $('[data-action="step-next"]',form).hidden = current === 3;
    $("#final-submit").hidden = current !== 3;
    if (current === 3) {
      const data = donationPayload(form,true);
      $("#donation-review").innerHTML = definition([["Food name",data.name],["Category",data.category],["Food type",tr(data.food_type)],
        ["Quantity",data.quantity+" "+data.unit],["Estimated servings",data.servings],["Expires",date(data.expires_at)],
        ["Pickup address",data.address],["Pickup from (IST)",date(data.pickup_start)],["Pickup until (IST)",date(data.pickup_end)],
        ["Allergens",data.allergens],["Storage conditions",data.storage],["Safety declaration",tr(data.declaration?"Confirmed":"Missing")]])
        + notice("Review the pickup window and allergen details before publishing.");
    }
    if (focus) $("[data-step]:not([hidden]) legend",form)?.scrollIntoView({block:"nearest"});
  };
  form.elements.images.addEventListener("change", () => {
    all("[data-preview]",form).forEach(el => { URL.revokeObjectURL(el.src); el.remove(); });
    for (const file of Array.from(form.elements.images.files).slice(0,5)) {
      const image = document.createElement("img");
      image.dataset.preview = "1"; image.alt = tr("Food image"); image.src = URL.createObjectURL(file); $("#previews").appendChild(image);
    }
  });
  state.cleanup = () => all("[data-preview]",form).forEach(el => URL.revokeObjectURL(el.src));
  const save = async publish => {
    const data = donationPayload(form,publish);
    if (publish && policy) {
      const consent = form.elements.safety_policy_consent;
      if (!consent.reportValidity()) return;
      data.accepted_safety_policy_version = policy.version;
    }
    const files = Array.from(form.elements.images.files);
    if (files.length + all("[data-existing-image]",form).length > 5 || files.some(file => file.size > 5*1024*1024)) {
      throw new Error("Choose up to five images, each no larger than 5 MB.");
    }
    if (!rowId && files.length) {
      const result = await send("/donations",donationPayload(form,false));
      rowId = result.id;
    }
    for (const file of files) {
      const parts = new FormData(); parts.append("file",file);
      await send("/donations/" + rowId + "/images",parts);
    }
    if (files.length) form.elements.images.value = "";
    const result = await send(rowId ? "/donations/"+rowId : "/donations",data,rowId?"PUT":"POST");
    toast(publish?"Donation saved.":"Draft saved."); go("/donation/"+result.id);
  };
  actionHandler(form,{"step-back":() => jump(current-1,true),"step-next":() => {
    const invalid = all("[data-step]:not([hidden]) input,[data-step]:not([hidden]) textarea",form).find(el => !el.checkValidity());
    if (invalid) { invalid.reportValidity(); return; }
    jump(current+1,true);
  },"save-draft":async trigger => {
    trigger.disabled = true;
    try { await save(false); } catch(error) { showError(form,error); }
    finally { trigger.disabled = false; }
  },"delete-image":async trigger => {
    await send("/donations/images/" + trigger.dataset.key,undefined,"DELETE");
    trigger.closest("[data-existing-image]").remove();
  }});
  bindForm(form,async () => { if (current === 3) await save(true); else jump(current+1,true); });
  jump(0);
}

const fmtAgreement = agreement => [
  ["Reference",agreement.reference],["Donation",agreement.snapshot.name],["Donor",agreement.snapshot.donor],
  ["NGO",agreement.snapshot.ngo],["Quantity",agreement.snapshot.quantity + " " + agreement.snapshot.unit],
  ["Servings",agreement.snapshot.servings],["Prepared at (IST)",date(agreement.snapshot.prepared_at)],
  ["Expires at (IST)",date(agreement.snapshot.expires_at)],["Storage conditions",agreement.snapshot.storage],
  ["Packaging details",agreement.snapshot.packaging],["Allergens",agreement.snapshot.allergens],
  ["Donor safety declaration",tr(agreement.snapshot.declaration?"Confirmed":"Missing")],
  ["Donor signature",date(agreement.donor_at)],["NGO signature",date(agreement.ngo_at)]
];
const requested = (text,action,id,variant = "outline") =>
  `<button type="button" class="btn ${variant}" data-action="${action}" data-key="${id}">${tr(text)}</button>`;
const conditionFields = (row, pickup) => `<div class="fields">${pickup ? field("Pickup code","code","","text","required inputmode=numeric pattern='[0-9]{6}' maxlength=6") : ""}
 ${field("Quantity","quantity",row.quantity,"number","required min=0.01 step=any")}${field("Servings","servings",row.servings,"number","required min=1 step=1")}
 ${check("Packaging is secure.","sealed",false,"required")}${check("Food appears suitable.","suitable",false,"required")}
 ${check("Required storage conditions were maintained.","storage_ok",false,"required")}${field("Notes","notes","","textarea","maxlength=2000")}</div>`;

export async function donationView(id, alive, rerender) {
  const item = await api("/donations/" + id);
  if (!alive()) return;
  const user = state.user, owner = item.donor_id === user.id, receiver = user.role === "ngo", ngo = receiver && item.ngo_id === user.id;
  const volunteer = user.role === "volunteer" && item.assignment?.volunteer_id === user.id;
  const admin = user.role === "admin", privateView = !!item.timeline;
  const listed = ["AVAILABLE","REQUESTED"].includes(item.status);
  const pickupOpen = item.pickup_end && new Date(item.pickup_end).getTime() > Date.now();
  const verified = user.verification?.status === "Verified";
  const requestStatus = item.my_request?.status;
  const canRequest = receiver && verified && !ngo && listed && pickupOpen && (!requestStatus || requestStatus === "Cancelled");
  const phone = String(item.phone || "").replace(/[ -]/g, "");
  const canContact = privateView && (ngo || volunteer) && /^(?:\+91)?[6-9]\d{9}$/.test(phone);
  const job = item.assignment, agreement = item.agreement;
  let receiverNotice = "", receiverAction = "";
  if (canRequest) {
    receiverNotice = "Send an acceptance request. The donor shares their phone number and pickup address after approving it.";
    receiverAction = button("Accept donation","request","hand-heart","primary");
  } else if (receiver && !ngo && listed && !verified) {
    receiverNotice = "Your organization must be verified before it can accept donations.";
    receiverAction = `<button type="button" class="btn primary" disabled>${icon("hand-heart")}${tr("Accept donation")}</button>`
      + link("NGO verification","#/verification","shield-check");
  } else if (receiver && !ngo && requestStatus === "Pending") {
    receiverNotice = listed ? "Request sent. The donor’s contact and pickup details will appear after approval." :
      "Contact details are shared with the organization approved for pickup.";
  } else if (receiver && !ngo && requestStatus === "Rejected") {
    receiverNotice = "The donor declined your request. Browse other donations to find food.";
  } else if (receiver && !ngo && listed && !pickupOpen) {
    receiverNotice = "The pickup window has ended.";
  } else if (ngo && item.status === "DELIVERED") {
    receiverNotice = "Delivery has been recorded. Check the food and confirm the quantity you received.";
    receiverAction = button("Confirm receipt","complete","circle-check","primary");
  }
  let workflow = "";
  if (owner && ["DRAFT","AVAILABLE"].includes(item.status)) workflow += link("Edit donation","#/edit/"+id,"pencil");
  if ((owner || admin) && (item.status === "DRAFT" || live.includes(item.status))) workflow += button("Cancel donation","cancel","x","danger");
  if (owner && item.status !== "DRAFT") workflow += button("Repeat donation","repeat","copy");
  if ((ngo || user.role === "ngo") && item.my_request && ["Pending","Accepted"].includes(item.my_request.status) && live.includes(item.status)) {
    workflow += requested("Cancel request","cancel-request",item.my_request.id);
  }
  if (agreement && item.status === "ACCEPTED" && ((owner && !agreement.donor_at) || (ngo && !agreement.ngo_at))) workflow += button("Sign agreement","sign","file-signature","primary");
  if (ngo && ["AGREEMENT_CONFIRMED","PICKUP_SCHEDULED"].includes(item.status)) workflow += button("Schedule pickup","schedule","calendar","primary");
  if (ngo && ["PICKUP_SCHEDULED","VOLUNTEER_ASSIGNED"].includes(item.status)) workflow += button("Assign volunteer","assign","user-round-plus","primary");
  if (owner && item.status === "VOLUNTEER_ASSIGNED" && job?.status === "Accepted") workflow += button("Issue pickup code","otp","key-round","primary");
  if (volunteer && item.status === "VOLUNTEER_ASSIGNED" && job?.status === "Pending") workflow += button("Accept assignment","accept-job","check","primary") + button("Decline assignment","decline-job","x");
  if (volunteer && item.status === "VOLUNTEER_ASSIGNED" && job?.status === "Accepted") workflow += button("Verify and collect","collect","package-check","primary");
  if (volunteer && item.status === "PICKED_UP") workflow += button("Confirm delivery","deliver","truck","primary");
  if ((owner || ngo || volunteer) && (live.includes(item.status) || ["PICKED_UP","DELIVERED"].includes(item.status))) workflow += button("Reject unsafe food","unsafe","shield-alert","danger");
  if (item.review_targets?.length) workflow += button("Leave a review","review","star");
  if ((owner || ngo || volunteer) && privateView) workflow += button("Report an issue","issue","flag");
  if (owner && ["AVAILABLE","REQUESTED"].includes(item.status)) workflow += button("Suggest NGOs","alternatives","sparkles") + button("Match food needs","match-needs","clipboard-list");
  if (item.status === "COMPLETED" && privateView) workflow += link("Download receipt","/api/v1/donations/"+id+"/documents/receipt.txt","download");
  paint(title(item.name || "Untitled draft",item.city,`<div class="actions">${status(item.status)}${link("Back to donations","#/donations","arrow-left","ghost")}</div>`)
  + (receiverNotice ? `<div class="notice between"><p>${tr(receiverNotice)}</p>${receiverAction ? `<div class="actions">${receiverAction}</div>` : ""}</div>` : "")
  + (workflow ? `<div class="card actions no-print">${workflow}</div>` : "")
  + `<div class="grid two spaced"><div class="stack"><section class="card"><h3>${tr("Food & handling")}</h3>
    ${item.image_ids?.length ? `<div class="preview">${item.image_ids.map(mid => `<img src="${imageUrl(mid)}" alt="${tr("Food image")}" loading="lazy">`).join("")}</div>` : ""}
    <p class="spaced">${esc(item.description)}</p>${definition([["Category",item.category],["Food type",tr(item.food_type)],
    ["Quantity",item.quantity+" "+item.unit],["Estimated servings",item.servings],["Ingredients",item.ingredients],
    ["Allergens",item.allergens],["Prepared at (IST)",date(item.prepared_at)],["Expires at (IST)",date(item.expires_at)],
    ["Storage conditions",item.storage],["Packaging details",item.packaging],["Temperature",item.temperature]])}
    ${item.safety_policy_acceptance ? `<p class="small muted">${tr("Donor food safety agreement accepted")} · ${tr("Version")} ${esc(item.safety_policy_acceptance.version)} · ${date(item.safety_policy_acceptance.accepted_at)}</p>` : ""}
    ${live.includes(item.status) && item.expires_at ? `<span class="timer badge" data-expiry="${esc(item.expires_at)}"></span>` : ""}</section>
    ${agreement ? `<section class="card"><h3>${tr("Digital agreement")}</h3>${definition(fmtAgreement(agreement))}
      <ul>${agreement.snapshot.terms.map(term => `<li>${tr(term)}</li>`).join("")}</ul><div class="actions no-print">
      ${link("Download agreement","/api/v1/donations/"+id+"/documents/agreement.txt","download")}${button("Print","print","printer")}</div></section>` : ""}
    </div><div class="stack"><section class="card"><h3>${tr("Pickup")}</h3>
    ${definition([["City",item.city],["Pickup from (IST)",date(item.pickup_start)],["Pickup until (IST)",date(item.pickup_end)],
    ...(privateView ? [["Pickup address",item.address],["PIN code",item.postcode],["Contact person",item.contact],["Contact number",item.phone],
    ["Scheduled pickup",date(item.pickup_at)],["Instructions",item.instructions],["Volunteer",job?.volunteer],["Assignment status",job?.status]] :
    [["Donor contact and address",tr("Shared after donor approval")]])])}
    <div class="actions no-print">${canContact ? link("Call donor","tel:"+phone,"phone","primary") + button("Copy phone number","copy-phone","copy") : ""}
    ${privateView && item.lat != null && item.lng != null ? `<a class="btn outline" rel="noopener noreferrer"
    href="https://www.openstreetmap.org/?mlat=${Number(item.lat)}&amp;mlon=${Number(item.lng)}#map=17/${Number(item.lat)}/${Number(item.lng)}">${icon("navigation")}${tr("Open pickup on map")}</a>` : ""}</div></section>
    ${item.requests?.length ? `<section class="card"><h3>${tr("Organization requests")}</h3>${item.requests.map(row => `<div class="list-item"><div><strong>${esc(row.organization)}</strong> ${status(row.status)}<p class="small muted">${esc(row.message)}</p></div>
    ${owner && row.status === "Pending" && ["AVAILABLE","REQUESTED"].includes(item.status) ? `<div class="actions">${requested("Accept","accept-request",row.id,"primary")}${requested("Decline","reject-request",row.id)}</div>` : ""}</div>`).join("")}</section>` : ""}
    ${privateView ? `<section class="card"><h3>${tr("Activity timeline")}</h3><ol class="timeline">${item.timeline.map(entry => `<li>${status(entry.status)} <time class="small muted" datetime="${esc(entry.created_at)}">${date(entry.created_at)}</time><div>${tr(entry.message)}</div></li>`).join("")}</ol></section>` : ""}
    </div></div>`);
  countdowns();
  const endpoint = "/donations/" + id;
  const update = async (suffix,data,message = "Donation updated.") => { await send(endpoint + suffix,data); toast(message); rerender(); };
  const reason = (name,suffix) => modal(name,field("Reason","reason","","textarea","required minlength=3 maxlength=2000"),data => update(suffix,data),name);
  const confirm = (label,suffix,data) => modal(label,`<p>${tr("Confirm this action to continue.")}</p>`,() => update(suffix,data),label);
  const decision = (target, action, label) => {
    const path = "/requests/" + target.dataset.key;
    if (action === "accept") {
      modal(label,notice("Approving shares your contact number and exact pickup address with this organization."),
        () => update(path,{action},"Request approved. The organization can now contact you."),label);
    } else confirm(label,path,{action});
  };
  const condition = (label,suffix,pickup) => {
    const collected = job?.collection || {};
    const instructions = pickup ? "Enter the pickup code and record the amount collected after checking the food." :
      "Record the amount actually received. Confirm the checks only after inspecting the food.";
    modal(label,`<p class="muted">${tr(instructions)}</p>` + conditionFields({quantity:collected.quantity || item.quantity,servings:collected.servings || item.servings},pickup),
      data => update(suffix,{...data,quantity:Number(data.quantity),servings:Number(data.servings),sealed:true,suitable:true,storage_ok:true}),label);
  };
  actionHandler($("#view"),{
    request:() => modal("Accept donation",
      `<p>${esc(item.name)} · ${number(item.quantity)} ${esc(item.unit)} · ${number(item.servings)} ${tr("servings")}</p>
       <p class="muted">${tr("The donor must approve this request before you can contact them or arrange pickup.")}</p>`
      + field("Message to donor (optional)","message","","textarea","maxlength=2000"),
      data => update("/requests",data,"Acceptance request sent."),"Send acceptance request"),
    "copy-phone":async () => {
      try { await navigator.clipboard.writeText(phone); toast("Donor phone number copied."); }
      catch { toast("Select the contact number in the pickup card to copy it.",true); }
    },
    cancel:() => reason("Cancel donation","/cancel"),
    "cancel-request":node => decision(node,"cancel","Cancel request"),
    "accept-request":node => decision(node,"accept","Accept request"),
    "reject-request":node => decision(node,"reject","Decline request"),
    sign:() => modal("Sign agreement",check("I have read and accept the recorded agreement.","accept",false,"required"),
      () => update("/agreement",{accept:true,reference:agreement.reference}),"Sign agreement"),
    schedule:() => modal("Schedule pickup",field("Pickup time (IST)","pickup_at",indianInput(item.pickup_at),"datetime-local","required"),
      data => update("/schedule",{pickup_at:indianDate(data.pickup_at)}),"Schedule pickup"),
    assign:async () => {
      const list = (await api("/volunteers")).filter(person => person.membership === "Approved" && person.available && person.active);
      if (!list.length) { toast("Invite an available volunteer before assigning a pickup.",true); return; }
      modal("Assign volunteer",select("Volunteer","volunteer_id",list.map(person => [person.user_id,person.name])),
        data => update("/assignment",{volunteer_id:Number(data.volunteer_id)}),"Assign volunteer");
    },
    "accept-job":() => confirm("Accept assignment","/assignment/response",{action:"accept"}),
    "decline-job":() => confirm("Decline assignment","/assignment/response",{action:"reject"}),
    otp:async () => {
      const code = await send(endpoint+"/otp");
      modal("Pickup code",`<p>${tr("Share this code in person with the assigned volunteer.")}</p><p class="metric"><strong>${esc(code.code)}</strong></p>
      <p class="muted">${tr("Expires")} ${date(code.expires_at)}</p>`);
    },
    collect:() => condition("Verify and collect","/collect",true),
    deliver:() => modal("Confirm delivery",field("Delivery notes","message","","textarea","maxlength=2000"),data => update("/deliver",data),"Confirm delivery"),
    complete:() => condition("Confirm receipt","/complete",false),
    unsafe:() => reason("Reject unsafe food","/unsafe"),
    repeat:async () => { const copy = await send(endpoint+"/repeat"); go("/edit/"+copy.id); },
    issue:() => modal("Report an issue",field("Subject","subject","","text","required minlength=3 maxlength=120")
      + field("Description","message","","textarea","required minlength=3 maxlength=2000") + (allocated.includes(item.status) || ["PICKED_UP","DELIVERED"].includes(item.status) ? check("Open a dispute to pause the donation.","dispute",false) : ""),
      async data => { await send("/complaints",{...data,donation_id:id,dispute:!!data.dispute}); toast("Report sent."); rerender(); },"Send report"),
    "match-needs":async () => {
      const needs = await api("/requirements?donation_id="+id);
      modal("Matching food requirements",needs.length ? needs.map(row => `<p><strong>${esc(row.title)}</strong> · ${esc(row.organization)} · ${number(row.servings)} ${tr("servings")}</p>`).join("") : empty("No current requirements match this donation."));
    },
    alternatives:async () => {
      const partners = await api(endpoint+"/alternatives");
      modal("Suggested organizations",partners.length ? partners.map(row => `<p><strong>${esc(row.organization)}</strong> · ${row.score}%</p>`).join("") : empty("No eligible organizations are configured nearby."));
    },
    review:() => modal("Leave a review",select("Participant","target_id",item.review_targets.map(row => [row.id,row.name]))
      + select("Stars","stars",[5,4,3,2,1]) + field("Review","comment","","textarea","maxlength=2000"),
      async data => { await send(endpoint+"/reviews",{target_id:Number(data.target_id),stars:Number(data.stars),comment:data.comment}); toast("Review submitted."); },"Submit review"),
    print:() => window.print()
  });
}
