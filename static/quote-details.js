(function () {
  var form = document.querySelector(".quote-details-form");
  if (!form) return;

  function showError(group, message) {
    group.classList.add("is-invalid");
    var error = group.querySelector(".quote-field-error");
    if (!error) {
      error = document.createElement("span");
      error.className = "quote-field-error";
      group.appendChild(error);
    }
    error.textContent = message;
  }

  function clearError(group) {
    group.classList.remove("is-invalid");
    var error = group.querySelector(".quote-field-error");
    if (error && error.getAttribute("data-client") === "1") error.remove();
  }

  function firstInvalid() {
    return form.querySelector(".is-invalid");
  }

  function focusGroup(group) {
    if (!group) return;
    group.scrollIntoView({ behavior: "smooth", block: "center" });
    var input = group.querySelector("input, textarea, select");
    if (input && input.focus) input.focus({ preventScroll: true });
  }

  form.addEventListener("submit", function (event) {
    var missing = null;
    form.querySelectorAll("[data-required]").forEach(function (group) {
      var kind = group.getAttribute("data-required");
      var ok = true;
      if (kind === "multi") ok = !!group.querySelector("input[type=checkbox]:checked");
      else if (kind === "one") ok = !!group.querySelector("input[type=radio]:checked");
      else {
        var field = group.querySelector("textarea, input[type=text]");
        ok = !!(field && field.value.trim());
      }
      if (ok) {
        clearError(group);
        return;
      }
      showError(group, kind === "multi" ? "Choose at least one option." : "Please answer this question.");
      var error = group.querySelector(".quote-field-error");
      if (error) error.setAttribute("data-client", "1");
      if (!missing) missing = group;
    });
    if (missing) {
      event.preventDefault();
      var banner = document.querySelector(".quote-form-error");
      if (!banner) {
        banner = document.createElement("p");
        banner.className = "quote-form-error";
        banner.setAttribute("role", "alert");
        form.parentNode.insertBefore(banner, form);
      }
      banner.textContent = "Please answer the highlighted questions.";
      focusGroup(missing);
    }
  });

  focusGroup(firstInvalid());
})();
