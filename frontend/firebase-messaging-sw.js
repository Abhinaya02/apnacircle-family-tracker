/* eslint-disable no-undef */
importScripts("https://www.gstatic.com/firebasejs/10.14.1/firebase-app-compat.js");
importScripts("https://www.gstatic.com/firebasejs/10.14.1/firebase-messaging-compat.js");

firebase.initializeApp({
  apiKey: "AIzaSyChZoO9SOjR2WQ3WWgQ74b1MORpHcJsj7c",
  authDomain: "apnacircle-family-tracker.firebaseapp.com",
  projectId: "apnacircle-family-tracker",
  storageBucket: "apnacircle-family-tracker.firebasestorage.app",
  messagingSenderId: "161980410796",
  appId: "1:161980410796:web:bf137fd7543e8f6ae16809",
});

const messaging = firebase.messaging();

messaging.onBackgroundMessage((payload) => {
  const title = payload.notification?.title || "ApnaCircle Alert";
  const options = {
    body: payload.notification?.body || "",
    icon: "/favicon.ico",
  };
  self.registration.showNotification(title, options);
});