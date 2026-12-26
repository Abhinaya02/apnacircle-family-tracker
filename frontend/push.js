import { initializeApp } from "https://www.gstatic.com/firebasejs/10.14.1/firebase-app.js";
import { getMessaging, getToken, onMessage } from "https://www.gstatic.com/firebasejs/10.14.1/firebase-messaging.js";

const firebaseConfig = {
  apiKey: "AIzaSyChZoO9SOjR2WQ3WWgQ74b1MORpHcJsj7c",
  authDomain: "apnacircle-family-tracker.firebaseapp.com",
  projectId: "apnacircle-family-tracker",
  storageBucket: "apnacircle-family-tracker.firebasestorage.app",
  messagingSenderId: "161980410796",
  appId: "1:161980410796:web:bf137fd7543e8f6ae16809",
};

const VAPID_KEY = "BBGuHF_xdWJztyFqiOXfFMdyeBhb0BvQu8I3l0r8ZrhaHjTrWzOxgcyXi2Dg0-wEhzqG47G5mBXoW3E4luMjXaE";

export async function enablePushNotifications(jwtToken) {
  if (!("Notification" in window) || !("serviceWorker" in navigator)) {
    console.warn("Push notifications not supported in this browser.");
    return;
  }

  const permission = await Notification.requestPermission();
  if (permission !== "granted") {
    console.info("Notification permission denied.");
    return;
  }

  const app = initializeApp(firebaseConfig);
  const messaging = getMessaging(app);

  const registration = await navigator.serviceWorker.register("/firebase-messaging-sw.js");
  const fcmToken = await getToken(messaging, {
    vapidKey: VAPID_KEY,
    serviceWorkerRegistration: registration,
  });

  if (fcmToken) {
    await fetch("/api/notifications/token", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${jwtToken}`,
      },
      body: JSON.stringify({ token: fcmToken }),
    });
    console.info("FCM device token registered.");
  }

  // Optional: show foreground alerts in console/toast when app tab is open
  onMessage(messaging, (payload) => {
    console.info("Foreground alert:", payload.notification?.title, payload.notification?.body);
  });
}