import { createApp } from "vue";
import App from "./App.vue";
import "./style.css";
import { initMapHost } from "./editor/mapHost";
import { initOverlay } from "./editor/overlay";

initMapHost();
createApp(App).mount("#app");
initOverlay();
