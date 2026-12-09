async function connectProfileEditor(form, updatePreview, resetPreview, showMessage) {
  const academic = form.dataset.profileType === "academic";
  const editableFields = academic ? ["bio", "city", "state", "fieldOfStudy", "credentials"] : ["bio", "city", "state"];
  const savedIndicator = document.querySelector("#saved-indicator");
  let savedProfile;
  let loadedAccountId;
  let saving = false;
  let accountChanged = false;

  function applyProfile(profile) {
    form.elements.fullName.value = profile.name;
    form.elements.email.value = profile.email;
    for (const field of editableFields) form.elements[field].value = profile[field];
    updatePreview();
  }

  function checkSession(response) {
    if (response.status !== 401) return true;
    form.hidden = true;
    showMessage("Your session has ended. Sign in to edit your profile.", "error");
    location.replace("/login.html");
    return false;
  }

  function requireReload() {
    accountChanged = true;
    form.inert = true;
    showMessage("The signed-in account changed. Reload this page to edit the current account's profile.", "error");
  }

  try {
    const response = await fetch("/api/profile");
    if (!checkSession(response)) return;
    if (!response.ok) throw new Error("Profile load failed");
    savedProfile = await response.json();
    if (typeof savedProfile.accountId !== "string" || !savedProfile.accountId) throw new Error("Profile account missing");
    loadedAccountId = savedProfile.accountId;
    if (savedProfile.profileType !== form.dataset.profileType) {
      location.replace(savedProfile.profileType === "academic" ? "/account2.html" : "/s-create.html");
      return;
    }
    applyProfile(savedProfile);
    form.hidden = false;
    showMessage("", "");
  } catch {
    showMessage("Could not load your profile. Check your connection and refresh the page.", "error");
    return;
  }

  form.addEventListener("input", () => {
    updatePreview();
    savedIndicator.hidden = true;
    showMessage("", "");
  });

  document.querySelector("#reset-button").addEventListener("click", () => {
    if (!window.confirm("Restore your saved profile and clear preview-only changes?")) return;
    form.reset();
    resetPreview();
    applyProfile(savedProfile);
    savedIndicator.hidden = true;
    showMessage("Restored your saved profile.", "success");
  });

  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (saving || accountChanged) return;
    const body = new URLSearchParams();
    for (const field of editableFields) body.set(field, form.elements[field].value.trim());

    saving = true;
    form.inert = true;
    form.setAttribute("aria-busy", "true");
    savedIndicator.hidden = true;
    showMessage("Saving your account profile…", "");
    try {
      const current = await fetch("/api/profile");
      if (!checkSession(current)) return;
      if (!current.ok) {
        showMessage("Could not verify the signed-in account. Your edits are still in the form. Try again.", "error");
        return;
      }
      if ((await current.json()).accountId !== loadedAccountId) {
        requireReload();
        return;
      }
      const response = await fetch("/api/profile", {
        method: "POST",
        headers: { "X-Requested-With": "MeetScientist", "X-Profile-Account": loadedAccountId },
        body
      });
      if (!checkSession(response)) return;
      if (response.status === 409) {
        requireReload();
        return;
      }
      if (!response.ok) {
        const message = response.status === 413 ? "The profile is too large. Shorten the biography or credentials."
          : await response.text();
        showMessage(message || "Could not save your profile. Try again.", "error");
        return;
      }
      savedProfile = await response.json();
      applyProfile(savedProfile);
      savedIndicator.hidden = false;
      showMessage("Account profile saved.", "success");
    } catch {
      showMessage("Could not connect to save your profile. Your edits are still in the form. Try again.", "error");
    } finally {
      saving = false;
      form.inert = accountChanged;
      form.removeAttribute("aria-busy");
    }
  });
}
