/**
 * FALAH ACADEMY — welcome-package e-mail DRAFTS (phase 53, President 2026-11-30)
 *
 * When a student is accepted, the portal's "Onboard new students" job makes the parent's login,
 * the welcome package and the office task. This script, in the SCHOOL Gmail, then makes a
 * DRAFT e-mail to the parent with the package attached and tells the President.
 * It NEVER sends anything: the President opens Gmail -> Drafts, checks it and presses Send.
 *
 * SETUP (school Google account, same project as "Zelle fees sync", ~3 min):
 * 1. script.google.com > the "Zelle fees sync" project > + (Files) > Script > name it
 *    "onboarding-drafts" > paste this file > Save. It uses that project's Script properties
 *    SUPABASE_URL and SUPABASE_SERVICE_KEY (the PROD project).
 * 2. Run installOnboardingDraftsTrigger once (authorise if Google asks): it adds a 10-minute trigger
 *    for syncOnboardingDrafts.
 */

function installOnboardingDraftsTrigger() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === "syncOnboardingDrafts") ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger("syncOnboardingDrafts").timeBased().everyMinutes(10).create();
  Logger.log("Trigger installed: syncOnboardingDrafts every 10 minutes.");
}

function syncOnboardingDrafts() {
  var props = PropertiesService.getScriptProperties();
  var url = (props.getProperty("SUPABASE_URL") || "").replace(/\/+$/, "");
  var key = props.getProperty("SUPABASE_SERVICE_KEY");
  if (!url || !key) { Logger.log("SUPABASE_URL / SUPABASE_SERVICE_KEY not set."); return; }

  var rows = obGet_(url, key, "onboarding?select=id,student_id,first_day,login,files&status=eq.package_ready&draft_id=is.null&order=package_at&limit=5");
  rows.forEach(function (o) {
    var sno = "?";
    try {
      var st = obGet_(url, key, "students?id=eq." + o.student_id + "&select=first_name,student_no")[0];
      sno = st.student_no;
      var ap = obGet_(url, key, "applicants?student_id=eq." + o.student_id + "&select=parent_name,parent_email")[0] || {};
      var enr = obGet_(url, key, "enrollments?student_id=eq." + o.student_id + "&status=eq.active&select=grade_name")[0] || {};
      var to = String(ap.parent_email || "").trim();
      if (!to) throw new Error("no parent e-mail on the application");

      // the separate parts, not the combined print file
      var attachments = (o.files || []).filter(function (f) { return !f.print; }).map(function (f) {
        var r = UrlFetchApp.fetch(url + "/storage/v1/object/admission-packages/" + f.path, {
          headers: { apikey: key, Authorization: "Bearer " + key }, muteHttpExceptions: true });
        if (r.getResponseCode() >= 300) throw new Error("could not download " + f.path + " (" + r.getResponseCode() + ")");
        return r.getBlob().setName(f.name).setContentType("application/pdf");
      });

      var m = obMessage_(st.first_name, ap.parent_name, enr.grade_name, o.first_day, o.login === "existing");
      var draft = GmailApp.createDraft(to, m.subject, m.text, { htmlBody: m.html, attachments: attachments, name: "Falah Academy" });
      obRpc_(url, key, "onboarding_draft_done", { p_id: o.id, p_draft: draft.getId() });
      Logger.log("Draft made for student " + sno);
    } catch (e) {
      Logger.log("Draft FAILED for student " + sno + ": " + e);
    }
  });
}

function obMessage_(first, parent, grade, firstDay, existingLogin) {
  var day = "";
  if (firstDay) {
    var d = new Date(firstDay + "T12:00:00");
    day = Utilities.formatDate(d, "America/Los_Angeles", "EEEE, MMMM d");
  }
  grade = ({ "Pre-K": "Pre-Kindergarten", "KG": "Kindergarten" })[grade] || grade;
  var greet = "Assalamu alaikum" + (parent ? " " + parent : "") + ",";
  var lines = [
    greet,
    "",
    "Alhamdulillah, " + first + " has been accepted into " + (grade || "Falah Academy") + " at Falah Academy for the 2026–2027 school year. We are delighted to welcome your family.",
    "",
    day ? first + "'s first day is " + day + ". Please arrive between 8:50 and 9:00 AM; classes run 9:00 AM – 2:00 PM, Monday to Thursday." : "",
    "",
    "Attached is " + first + "'s welcome package:",
    "• Welcome letter",
    existingLogin ? "• (You already have a Family Portal login; " + first + " now appears in it.)"
                  : "• Family Portal login: your username and a temporary password. You will choose your own password the first time you sign in.",
    "• Supply list",
    "• Family orientation guide",
    "• Three forms to print, fill in, sign and bring on the first day: medical & allergy, photo/media consent, and point of contact & emergency contact.",
    "",
    "Please also bring " + first + "'s birth certificate and immunization record (Certificate of Immunization Status).",
    "",
    "Get the Falah Academy app for school alerts, attendance, class updates, fees and receipts: falahacademywa.org/app",
    "",
    "If you have any questions, reply to this e-mail or call or WhatsApp us at (301) 919-0106.",
    "",
    "Warm regards,",
    "Muneeb Abbasi",
    "Principal, Falah Academy",
    "falahacademywa@gmail.com | (301) 919-0106 | falahacademywa.org"
  ].filter(function (l, i, a) { return !(l === "" && a[i - 1] === ""); });
  var esc = function (s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); };
  var html = lines.map(function (l) {
    if (l === "Muneeb Abbasi") return "<b>Muneeb Abbasi</b><br>";
    return l === "" ? "<br>" : esc(l) + "<br>";
  }).join("\n").replace("falahacademywa.org/app", '<a href="https://falahacademywa.org/app/">falahacademywa.org/app</a>');
  return {
    subject: "Welcome to Falah Academy — " + first + "'s admission package",
    text: lines.join("\n"),
    html: '<div style="font-family:Arial,sans-serif;font-size:14px;line-height:1.5;color:#202124">' + html + "</div>"
  };
}

function obGet_(url, key, path) {
  var r = UrlFetchApp.fetch(url + "/rest/v1/" + path, { headers: { apikey: key, Authorization: "Bearer " + key }, muteHttpExceptions: true });
  if (r.getResponseCode() >= 300) throw new Error("GET " + path.split("?")[0] + " failed: " + r.getResponseCode());
  return JSON.parse(r.getContentText() || "[]");
}

function obRpc_(url, key, fn, args) {
  var r = UrlFetchApp.fetch(url + "/rest/v1/rpc/" + fn, {
    method: "post", contentType: "application/json", payload: JSON.stringify(args),
    headers: { apikey: key, Authorization: "Bearer " + key }, muteHttpExceptions: true });
  if (r.getResponseCode() >= 300) throw new Error(fn + " failed: " + r.getResponseCode() + " " + r.getContentText().slice(0, 200));
}
