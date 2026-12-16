import { initializeApp } from "https://www.gstatic.com/firebasejs/12.8.0/firebase-app.js";
import { getFirestore } from "https://www.gstatic.com/firebasejs/12.8.0/firebase-firestore.js";
import { getAuth, GoogleAuthProvider } from "https://www.gstatic.com/firebasejs/12.8.0/firebase-auth.js";

export const firebaseConfig = {
  apiKey: "AIzaSyA3EJO54Yt-Umf2DOg1CpaqHba1zyafIOY",
  authDomain: "habitly-5c746.firebaseapp.com",
  projectId: "habitly-5c746",
  storageBucket: "habitly-5c746.firebasestorage.app",
  messagingSenderId: "825848168151",
  appId: "1:825848168151:web:63e15ae69e860ddd967a92"
};

export const firebaseApp = initializeApp(firebaseConfig);
export const auth = getAuth(firebaseApp);
export const db = getFirestore(firebaseApp);
export const googleProvider = new GoogleAuthProvider();
googleProvider.setCustomParameters({ prompt: "select_account" });
