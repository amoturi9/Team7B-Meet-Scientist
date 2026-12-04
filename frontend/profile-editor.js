function readProfileList(value) {
  try {
    const list = JSON.parse(value);
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

async function connectProfileEditor({
  form, fields, subjectsList, savedIndicator, updatePreview, showMessage,
  getProfileFromForm, role, clearPicture,
}) {
  const setDisabled = (disabled) => {
    for (const control of form.elements) control.disabled = disabled;
  };

  form.addEventListener("input", updatePreview);
  form.addEventListener("change", updatePreview);
  setDisabled(true);
  showMessage("Loading your profile…", "");

  let profileSession;
  try {
    const response = await fetch("/api/profile");
    if (response.status === 401) {
      showMessage("Log in to load and save your profile.", "error");
      return;
    }
    if (!response.ok) throw new Error("Could not load your profile. Refresh to try again.");
    profileSession = response.headers.get("X-Profile-Session");
    if (!profileSession) throw new Error("Profile session is missing.");
    const { role: accountRole, profile } = await response.json();
    if (accountRole !== role) {
      const editor = accountRole === "scientist" ? "Scholar" : "Basic";
      showMessage(`Open the ${editor} profile editor for your account from My account.`, "error");
      return;
    }

    if (profile) {
      for (const [name, field] of Object.entries(fields)) field.value = profile[name] || "";

      const subjects = readProfileList(profile.subjects);
      subjectsList.querySelectorAll(".subject-option").forEach((item) => {
        const subject = subjects.find((entry) => entry?.name === item.dataset.subject);
        if (!subject) return;
        item.querySelector('input[type="checkbox"]').checked = true;
        item.classList.add("selected");
        const level = item.querySelector("select");
        if ([...level.options].some((option) => option.value === subject.level)) {
          level.value = subject.level;
        }
      });

      const goals = readProfileList(profile.goals);
      form.querySelectorAll('input[name="goals"]').forEach((input) => {
        input.checked = goals.includes(input.value);
      });
      form.querySelectorAll('input[name="connectionMode"]').forEach((input) => {
        if (input.value === profile.connectionMode) input.checked = true;
      });
    }

    updatePreview();
    if (profile) {
      savedIndicator.hidden = false;
      savedIndicator.textContent = "Saved profile loaded";
    }
  } catch {
    showMessage("Could not load your profile. Refresh to try again.", "error");
    return;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;

    const { profilePicture, subjects, goals, ...profile } = getProfileFromForm();
    const body = new URLSearchParams({
      ...profile,
      location: [profile.city, profile.state].filter(Boolean).join(", "),
      subjects: JSON.stringify(subjects),
      goals: JSON.stringify(goals),
    });
    setDisabled(true);
    savedIndicator.hidden = true;
    showMessage("Saving your profile…", "");
    let reloadRequired = false;
    try {
      const response = await fetch("/api/profile", {
        method: "POST",
        headers: { "X-Requested-With": "MeetScientist", "X-Profile-Session": profileSession },
        body,
      });
      if (response.status === 401) {
        reloadRequired = true;
        showMessage("Your session has ended. Log in to save your profile.", "error");
      } else if (response.status === 409) {
        reloadRequired = true;
        showMessage("Your sign-in changed. Reload this page before editing your profile.", "error");
      } else if (!response.ok) {
        const detail = response.status === 400 ? await response.text() : "";
        showMessage(detail || "Could not save your profile. Try again.", "error");
      } else {
        showMessage("Your profile was saved.", "success");
      }
    } catch {
      showMessage("Could not reach the server. Try saving again.", "error");
    } finally {
      if (!reloadRequired) setDisabled(false);
    }
  });

  form.querySelector("#reset-button").addEventListener("click", () => {
    if (!window.confirm("Clear the fields on this page? Your saved profile will stay in your account.")) return;
    form.reset();
    subjectsList.querySelectorAll(".subject-option").forEach((item) => item.classList.remove("selected"));
    clearPicture();
    updatePreview();
    showMessage("The form has been cleared.", "success");
  });
  setDisabled(false);
}
