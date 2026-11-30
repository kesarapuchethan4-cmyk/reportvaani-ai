import {
  createUserWithEmailAndPassword,
  onIdTokenChanged,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
  updateProfile,
} from "firebase/auth";
import {
  createGoogleProvider,
  getFirebaseAuth,
  isFirebaseConfigured,
} from "@/lib/firebase";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL ||
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  "http://localhost:8000"
).replace(/\/+$/, "");

const TOKEN_KEY = "rv_access_token";
const USER_KEY = "rv_auth_user";

export interface LocalAuthUser {
  id: string;
  email: string;
  full_name?: string;
}

let tokenSyncStarted = false;

export function formatFirebaseAuthError(err: unknown): string {
  const code =
    typeof err === "object" && err !== null && "code" in err
      ? String((err as { code?: unknown }).code ?? "")
      : "";
  switch (code) {
    case "auth/invalid-credential":
    case "auth/wrong-password":
    case "auth/user-not-found":
      return "Invalid email or password.";
    case "auth/email-already-in-use":
      return "An account with this email already exists.";
    case "auth/weak-password":
      return "Password must be at least 6 characters.";
    case "auth/invalid-email":
      return "Please enter a valid email address.";
    case "auth/too-many-requests":
      return "Too many attempts. Please wait a moment and try again.";
    case "auth/network-request-failed":
      return "Network error. Please check your internet connection and try again.";
    case "auth/popup-closed-by-user":
      return "Sign-in popup was closed before completing.";
    default:
      return err instanceof Error ? err.message : "Authentication failed.";
  }
}

export function startFirebaseTokenSync(): void {
  if (typeof window === "undefined" || tokenSyncStarted) return;
  const auth = getFirebaseAuth();
  if (!auth) return;
  tokenSyncStarted = true;

  // onIdTokenChanged fires on sign-in, sign-out, and token refresh
  onIdTokenChanged(auth, async (user) => {
    if (!user) {
      const hadSession =
        localStorage.getItem(TOKEN_KEY) !== null ||
        localStorage.getItem(USER_KEY) !== null;
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
      if (hadSession) {
        window.dispatchEvent(new Event("rv-auth-changed"));
      }
      return;
    }
    const token = await user.getIdToken();
    saveSession(token, {
      id: user.uid,
      email: user.email ?? "",
      full_name: user.displayName ?? "",
    });
  });
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  if (isFirebaseConfigured()) {
    startFirebaseTokenSync();
  }
  return localStorage.getItem(TOKEN_KEY);
}

export async function getValidAccessToken(
  forceRefresh = false
): Promise<string | null> {
  if (typeof window === "undefined") return null;
  const auth = getFirebaseAuth();
  if (!auth) {
    return localStorage.getItem(TOKEN_KEY);
  }
  startFirebaseTokenSync();
  await auth.authStateReady();
  const user = auth.currentUser;
  if (!user) {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    return null;
  }
  const token = await user.getIdToken(forceRefresh);
  saveSession(token, {
    id: user.uid,
    email: user.email ?? "",
    full_name: user.displayName ?? "",
  });
  return token;
}

export async function authFetch(
  input: RequestInfo | URL,
  init: RequestInit = {}
): Promise<Response> {
  const token = await getValidAccessToken(false);
  const headers = new Headers(init.headers);
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const res = await fetch(input, { ...init, headers });
  if (res.status === 401 && isFirebaseConfigured()) {
    const refreshed = await getValidAccessToken(true);
    if (refreshed) {
      const retryHeaders = new Headers(init.headers);
      retryHeaders.set("Authorization", `Bearer ${refreshed}`);
      return fetch(input, { ...init, headers: retryHeaders });
    }
  }
  return res;
}

export function getStoredUser(): LocalAuthUser | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as LocalAuthUser;
  } catch {
    return null;
  }
}

export function saveSession(token: string, user: LocalAuthUser): void {
  if (typeof window === "undefined") return;
  const serializedUser = JSON.stringify(user);
  const prevToken = localStorage.getItem(TOKEN_KEY);
  const prevUser = localStorage.getItem(USER_KEY);
  if (prevToken === token && prevUser === serializedUser) {
    return;
  }
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, serializedUser);
  if (prevUser !== serializedUser) {
    window.dispatchEvent(new Event("rv-auth-changed"));
  }
}

export async function clearSession(): Promise<void> {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  const auth = getFirebaseAuth();
  if (auth) {
    await signOut(auth).catch(() => {});
  }
  window.dispatchEvent(new Event("rv-auth-changed"));
}

export async function loginWithEmail(
  email: string,
  password: string
): Promise<LocalAuthUser> {
  const auth = getFirebaseAuth();
  if (!auth) {
    throw new Error(
      "Firebase Authentication is not configured. Check NEXT_PUBLIC_FIREBASE_* variables."
    );
  }
  try {
    const cred = await signInWithEmailAndPassword(auth, email.trim(), password);
    const token = await cred.user.getIdToken();
    const user: LocalAuthUser = {
      id: cred.user.uid,
      email: cred.user.email ?? email.trim(),
      full_name: cred.user.displayName ?? "",
    };
    saveSession(token, user);
    return user;
  } catch (err) {
    throw new Error(formatFirebaseAuthError(err));
  }
}

export async function signupWithEmail(
  email: string,
  password: string,
  fullName: string
): Promise<LocalAuthUser> {
  const auth = getFirebaseAuth();
  if (!auth) {
    throw new Error(
      "Firebase Authentication is not configured. Check NEXT_PUBLIC_FIREBASE_* variables."
    );
  }
  try {
    const cred = await createUserWithEmailAndPassword(
      auth,
      email.trim(),
      password
    );
    const cleanName = fullName.trim();
    if (cleanName) {
      await updateProfile(cred.user, { displayName: cleanName });
    }
    const token = await cred.user.getIdToken(true);
    const user: LocalAuthUser = {
      id: cred.user.uid,
      email: cred.user.email ?? email.trim(),
      full_name: cleanName,
    };
    saveSession(token, user);
    return user;
  } catch (err) {
    throw new Error(formatFirebaseAuthError(err));
  }
}

export async function signInWithGoogle(): Promise<LocalAuthUser> {
  const auth = getFirebaseAuth();
  if (!auth) {
    throw new Error("Google Sign-In requires Firebase configuration.");
  }
  try {
    const cred = await signInWithPopup(auth, createGoogleProvider());
    const token = await cred.user.getIdToken();
    const user: LocalAuthUser = {
      id: cred.user.uid,
      email: cred.user.email ?? "",
      full_name: cred.user.displayName ?? "",
    };
    saveSession(token, user);
    return user;
  } catch (err) {
    throw new Error(formatFirebaseAuthError(err));
  }
}

export async function sendPasswordReset(email: string): Promise<void> {
  const auth = getFirebaseAuth();
  if (!auth) {
    throw new Error("Password reset email requires Firebase configuration.");
  }
  try {
    await sendPasswordResetEmail(auth, email.trim());
  } catch (err) {
    throw new Error(formatFirebaseAuthError(err));
  }
}
