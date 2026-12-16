import {
  getRedirectResult,
  onAuthStateChanged,
  signInWithPopup,
  signInWithRedirect,
  signOut
} from "https://www.gstatic.com/firebasejs/12.8.0/firebase-auth.js";
import { auth, googleProvider } from "../config/firebase.js";
import {
  attachCloudListeners,
  detachCloudListeners,
  loadUserFromCloud
} from "../services/storage.js";
import { escapeHTML, store, toast } from "../state/store.js";

function friendlyAuthError(code) {
  const host = typeof window !== "undefined" && window.location?.hostname ? window.location.hostname : "this domain";
  const map = {
    "auth/popup-closed-by-user": "Sign-in window was closed before finishing. Please try again.",
    "auth/cancelled-popup-request": "Sign-in window was closed before finishing. Please try again.",
    "auth/popup-blocked": "Popup was blocked by the browser. Please allow popups for this site and try again.",
    "auth/network-request-failed": "Network error reaching Google/Firebase Auth. Check your connection and try again.",
    "auth/internal-error": "Google sign-in encountered an internal error. Check Firebase Authorized Domains and try again.",
    "auth/unauthorized-domain":
      `This domain (${host}) isn't authorized for sign-in yet. In Firebase Console → Authentication → Settings → Authorized domains, add "${host}".`,
    "auth/operation-not-allowed":
      "Google sign-in isn't enabled for this project yet. In Firebase Console → Authentication → Sign-in method, enable Google."
  };
  return map[code] || `Google sign-in could not start (${code || "unknown"}). Please try again.`;
}

function friendlyCloudError(code) {
  const map = {
    "permission-denied":
      "Firestore is blocking access to your data (permission-denied). In the Firebase console, open Firestore Database → Rules and allow a signed-in user to read/write their own document, e.g.:\n\nmatch /users/{userId} {\n  allow read, write: if request.auth != null && request.auth.uid == userId;\n}",
    unavailable: "Could not reach the cloud database. Check your connection and tap retry.",
    "failed-precondition":
      "Firestore hasn't been created for this project yet. In the Firebase console, open Firestore Database and click Create database.",
    "not-found":
      "Firestore hasn't been created for this project yet. In the Firebase console, open Firestore Database and click Create database."
  };
  return map[code] || `Couldn't load your Habitly account (${code}). Tap retry, or double-check your Firebase setup.`;
}

function updateUserUI(user) {
  document.getElementById("userName").textContent = user.displayName || user.email || "Habitly user";
  const avatar = document.getElementById("userAvatar");
  if (user.photoURL) {
    avatar.innerHTML = `<img src="${escapeHTML(user.photoURL)}" alt="">`;
  } else {
    avatar.textContent = (user.displayName || user.email || "H").trim().charAt(0).toUpperCase();
  }
}

export function initAuth({ onAppReady, onTelemetryUpdate, onSettingsSync }) {
  const loginScreen = document.getElementById("loginScreen");
  const appShell = document.getElementById("appShell");
  const googleLogin = document.getElementById("googleLogin");
  const googleLoginText = document.getElementById("googleLoginText");
  const authError = document.getElementById("authError");
  const retryCloud = document.getElementById("retryCloud");
  const logoutBtn = document.getElementById("logoutBtn");

  function setGoogleButtonLoading(loading) {
    googleLogin.disabled = loading;
    googleLoginText.textContent = loading ? "Opening Google…" : "Continue with Google";
  }

  // Loading cloud data and rendering the UI are kept as two separate try/catch
  // blocks. A genuine cloud/Firestore failure keeps the user signed in to
  // Firebase Auth (so retrying doesn't force them through Google's account
  // chooser again) and shows a clear message instead of silently signing out.
  // A rendering bug must never be mistaken for an auth/cloud failure and must
  // never sign the user out — that mismatch was why the login screen
  // sometimes stayed up even after the account showed as authenticated.
  async function enterApp(user) {
    setGoogleButtonLoading(true);
    retryCloud.style.display = "none";
    authError.textContent = "Loading your Habitly account…";
    try {
      await loadUserFromCloud(user);
      store.cloudReady = true;
    } catch (error) {
      console.error("Cloud account error:", error);
      store.cloudReady = false;
      authError.textContent = friendlyCloudError(error?.code || "unknown-error", user.uid);
      retryCloud.style.display = "inline-block";
      setGoogleButtonLoading(false);
      return;
    }

    try {
      updateUserUI(user);
      if (onAppReady) onAppReady();
      attachCloudListeners(user, { onTelemetryUpdate, onSettingsSync });
    } catch (renderError) {
      console.error("Render error (non-fatal, staying signed in):", renderError);
    }

    loginScreen.style.display = "none";
    appShell.style.display = "block";
    authError.textContent = "";
    retryCloud.style.display = "none";
    document.getElementById("saveStatus").textContent = "● Cloud account connected";
    document.getElementById("sideSave").textContent = "Cloud synced";
    setGoogleButtonLoading(false);
  }

  googleLogin.addEventListener("click", async () => {
    authError.textContent = "";
    retryCloud.style.display = "none";
    setGoogleButtonLoading(true);
    try {
      await signInWithPopup(auth, googleProvider);
      // onAuthStateChanged picks this up from here and loads the account.
    } catch (error) {
      console.error("Google sign-in error:", error);
      if (
        error.code === "auth/popup-blocked" ||
        error.code === "auth/operation-not-supported-in-this-environment" ||
        (typeof window !== "undefined" && window.pywebview && error.code === "auth/internal-error")
      ) {
        try {
          await signInWithRedirect(auth, googleProvider);
          return;
        } catch (redirectError) {
          console.error("Google redirect fallback error:", redirectError);
          authError.textContent = friendlyAuthError(redirectError.code);
        }
      } else {
        authError.textContent = friendlyAuthError(error.code);
      }
      setGoogleButtonLoading(false);
    }
  });

  retryCloud.addEventListener("click", () => {
    if (store.currentUser) enterApp(store.currentUser);
  });

  logoutBtn.addEventListener("click", async () => {
    try {
      detachCloudListeners();
      await signOut(auth);
    } catch (error) {
      console.error("Logout error:", error);
      toast("Could not log out. Please try again.");
    }
  });

  onAuthStateChanged(auth, user => {
    store.authReady = true;
    if (user) {
      store.currentUser = user;
      enterApp(user);
    } else {
      detachCloudListeners();
      store.currentUser = null;
      store.cloudReady = false;
      appShell.style.display = "none";
      loginScreen.style.display = "grid";
      retryCloud.style.display = "none";
      setGoogleButtonLoading(false);
    }
  });

  // Catches errors from the signInWithRedirect fallback path.
  getRedirectResult(auth).catch(error => {
    console.error("Google redirect result error:", error);
    authError.textContent = friendlyAuthError(error.code);
    setGoogleButtonLoading(false);
  });
}
