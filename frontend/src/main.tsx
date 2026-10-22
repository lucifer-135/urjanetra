import "@fontsource-variable/dm-sans";
import "@fontsource-variable/sora";
import "@fontsource/noto-sans-devanagari/400.css";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { RoleProvider } from "./app/role";
import { appRoutes } from "./app/routes";
import "./index.css";

const queryClient = new QueryClient();
const router = createBrowserRouter(appRoutes);

const root = document.getElementById("root");
if (root === null) throw new Error("index.html has no #root element.");

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RoleProvider>
        <RouterProvider router={router} />
      </RoleProvider>
    </QueryClientProvider>
  </StrictMode>,
);
