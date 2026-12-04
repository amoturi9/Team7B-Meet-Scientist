const subjectOptions = [
  "Mathematics",
  "Computer Science",
  "Physics",
  "Chemistry",
  "Biology",
  "Engineering",
  "Data Science",
  "Robotics",
  "Artificial Intelligence",
  "Environmental Science",
  "Astronomy",
  "Statistics"
];

const form = document.querySelector("#profile-form");
const subjectsList = document.querySelector("#subjects-list");
const message = document.querySelector("#form-message");
const savedIndicator = document.querySelector("#saved-indicator");
const bioInput = document.querySelector("#bio");
const bioCount = document.querySelector("#bio-count");
const profilePictureInput = document.querySelector("#profile-picture");
let profilePicture = "";

const fields = {
  fullName: document.querySelector("#fullName"),
  email: document.querySelector("#email"),
  careerField: document.querySelector("#career-field"),
  occupation: document.querySelector("#occupation"),
  studyField: document.querySelector("#study-field"),
  credentials: document.querySelector("#credentials"),
  city: document.querySelector("#city"),
  state: document.querySelector("#state"),
  bio: bioInput,
};

function makeSubjectOptions() {
  subjectsList.innerHTML = "";

  subjectOptions.forEach((subject, index) => {
    const wrapper = document.createElement("div");
    wrapper.className = "subject-option";
    wrapper.dataset.subject = subject;

    const label = document.createElement("label");
    label.className = "subject-check";

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.name = "subjects";
    checkbox.value = subject;
    checkbox.id = `subject-${index}`;

    const labelText = document.createElement("span");
    labelText.textContent = subject;

    const level = document.createElement("select");
    level.className = "subject-level";
    level.name = `level-${index}`;
    level.setAttribute("aria-label", `${subject} skill level`);

    ["Beginner", "Intermediate", "Advanced", "Expert"].forEach((levelName) => {
      const option = document.createElement("option");
      option.value = levelName;
      option.textContent = levelName;
      if (levelName === "Intermediate") option.selected = true;
      level.appendChild(option);
    });

    checkbox.addEventListener("change", () => {
      wrapper.classList.toggle("selected", checkbox.checked);
      updatePreview();
    });
    level.addEventListener("change", updatePreview);

    label.append(checkbox, labelText);
    wrapper.append(label, level);
    subjectsList.appendChild(wrapper);
  });
}

function selectedSubjects() {
  return [...subjectsList.querySelectorAll(".subject-option")]
    .filter((item) => item.querySelector('input[type="checkbox"]').checked)
    .map((item) => ({
      name: item.dataset.subject,
      level: item.querySelector("select").value
    }));
}

function selectedGoals() {
  return [...form.querySelectorAll('input[name="goals"]:checked')].map((input) => input.value);
}

function selectedConnectionMode() {
  return form.querySelector('input[name="connectionMode"]:checked')?.value || "In person";
}

function getProfileFromForm() {
  return {
    fullName: fields.fullName.value.trim(),
    email: fields.email.value.trim(),
    careerField: fields.careerField.value.trim(),
    occupation: fields.occupation.value.trim(),
    studyField: fields.studyField.value.trim(),
    credentials: fields.credentials.value.trim(),
    city: fields.city.value.trim(),
    state: fields.state.value.trim(),
    bio: fields.bio.value.trim(),
    profilePicture: profilePicture,
    subjects: selectedSubjects(),
    goals: selectedGoals(),
    connectionMode: selectedConnectionMode()
  };
}

function addTag(container, title, subtitle = "") {
  const tag = document.createElement("span");
  tag.className = "tag";
  const titleText = document.createElement("span");
  titleText.textContent = title;
  tag.appendChild(titleText);

  if (subtitle) {
    const detail = document.createElement("small");
    detail.textContent = subtitle;
    tag.appendChild(detail);
  }
  container.appendChild(tag);
}

function updatePreview() {
  const profile = getProfileFromForm();

  document.querySelector("#preview-name").textContent = profile.fullName || "Your name";
  const avatar = document.querySelector("#preview-avatar");
  if (profile.profilePicture) {
  avatar.textContent = "";
  avatar.style.backgroundImage = `url("${profile.profilePicture}")`;
  avatar.style.backgroundSize = "cover";
  avatar.style.backgroundPosition = "center";
  } else {
  avatar.style.backgroundImage = "none";
  avatar.textContent = profile.fullName
    ? profile.fullName.charAt(0).toUpperCase()
    : "?";
  }
  document.querySelector("#preview-career-field").textContent =
  profile.occupation || "Your occupation";

  document.querySelector("#preview-study-field").textContent =
  profile.careerField || "Your career field";


  const bioPreview = document.querySelector("#preview-bio");
  bioPreview.textContent = profile.bio || "Your introduction will show up here as you type.";
  bioPreview.classList.toggle("muted", !profile.bio);

  const subjectContainer = document.querySelector("#preview-subjects");
  subjectContainer.replaceChildren();
  if (profile.subjects.length) {
    profile.subjects.forEach((subject) => addTag(subjectContainer, subject.name, subject.level));
  } else {
    const empty = document.createElement("span");
    empty.className = "empty-tag";
    empty.textContent = "Choose your subjects";
    subjectContainer.appendChild(empty);
  }

  const goalsContainer = document.querySelector("#preview-goals");
  goalsContainer.replaceChildren();
  if (profile.goals.length) {
    profile.goals.forEach((goal) => addTag(goalsContainer, goal));
  } else {
    const empty = document.createElement("span");
    empty.className = "empty-tag";
    empty.textContent = "Choose your goals";
    goalsContainer.appendChild(empty);
  }

  document.querySelector("#preview-location").textContent = [profile.city, profile.state].filter(Boolean).join(", ") || "Location not added";
  document.querySelector("#preview-mode").textContent = profile.connectionMode;
  bioCount.textContent = String(profile.bio.length);
  savedIndicator.hidden = true;
  message.textContent = "";
  message.className = "form-message";
}

function showMessage(text, type) {
  message.textContent = text;
  message.className = `form-message ${type}`;
}

profilePictureInput.addEventListener("change", () => {
  const file = profilePictureInput.files[0];

  if (!file) return;

  if (!file.type.startsWith("image/")) {
    showMessage("Please upload a valid file.", "error");
    profilePictureInput.value = "";
    return;
  }

  if (file.size > 1024 * 1024) {
    showMessage("File must be smaller than 1 MB.", "error");
    profilePictureInput.value = "";
    return;
  }

  const reader = new FileReader();

  reader.onload = () => {
    profilePicture = reader.result;
    updatePreview();
  };

  reader.onerror = () => {
    showMessage("Could not load the selected file.", "error");
  };

  reader.readAsDataURL(file);
});

makeSubjectOptions();
updatePreview();
connectProfileEditor({ form, fields, subjectsList, savedIndicator, updatePreview,
  showMessage, getProfileFromForm, role: "scientist",
  clearPicture: () => { profilePicture = ""; },
});
