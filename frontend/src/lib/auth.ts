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

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

const TOKEN_KEY = "rv_access_token";
const USER_KEY = "rv_auth_user";

export interface LocalAuthUser {
  id: string;
  email: string;
  full_name?: string;
}

let tokenSyncStarted = false;

export function startFirebaseTokenSync(): void {
  if (typeof window === "undefined" || tokenSyncStarted) return;
  const auth = getFirebaseAuth();
  if (!auth) return;
  tokenSyncStarted = true;
  onIdTokenChanged(auth, async (user) => {
    if (!user) {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
      window.dispatchEvent(new Event("rv-auth-changed"));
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
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
  window.dispatchEvent(new Event("rv-auth-changed"));
}

export function clearSession(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  const auth = getFirebaseAuth();
  if (auth) {
    void signOut(auth).catch(() => {});
  }
  window.dispatchEvent(new Event("rv-auth-changed"));
}

export async function loginWithEmail(
  email: string,
  password: string
): Promise<LocalAuthUser> {
  const auth = getFirebaseAuth();
  if (auth) {
    const cred = await signInWithEmailAndPassword(auth, email.trim(), password);
    const token = await cred.user.getIdToken();
    const user: LocalAuthUser = {
      id: cred.user.uid,
      email: cred.user.email ?? email.trim(),
      full_name: cred.user.displayName ?? "",
    };
    saveSession(token, user);
    return user;
  }

  const res = await fetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Invalid email or password.");
  }
  saveSession(data.access_token, data.user);
  return data.user as LocalAuthUser;
}

export async function signupWithEmail(
  email: string,
  password: string,
  fullName: string
): Promise<LocalAuthUser> {
  const auth = getFirebaseAuth();
  if (auth) {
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
  }

  const res = await fetch(`${API_BASE_URL}/auth/signup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password, full_name: fullName }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Could not create account.");
  }
  saveSession(data.access_token, data.user);
  return data.user as LocalAuthUser;
}

export async function signInWithGoogle(): Promise<LocalAuthUser> {
  const auth = getFirebaseAuth();
  if (!auth) {
    throw new Error("Google Sign-In requires Firebase configuration.");
  }
  const cred = await signInWithPopup(auth, createGoogleProvider());
  const token = await cred.user.getIdToken();
  const user: LocalAuthUser = {
    id: cred.user.uid,
    email: cred.user.email ?? "",
    full_name: cred.user.displayName ?? "",
  };
  saveSession(token, user);
  return user;
}

export async function sendPasswordReset(email: string): Promise<void> {
  const auth = getFirebaseAuth();
  if (!auth) {
    throw new Error("Password reset email requires Firebase configuration.");
  }
  await sendPasswordResetEmail(auth, email.trim());
}
