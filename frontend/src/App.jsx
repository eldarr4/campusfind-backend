import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import Layout from "./components/Layout";
import { Spinner } from "./components/ui";
import { useAuth } from "./lib/auth";
import AuthPage from "./pages/AuthPage";
import Browse from "./pages/Browse";
import ItemPage from "./pages/ItemPage";
import PostItem from "./pages/PostItem";
import MyPosts from "./pages/MyPosts";
import Claims from "./pages/Claims";
import Monitoring from "./pages/Monitoring";

function RequireAuth({ children, admin }) {
  const { user, ready } = useAuth();
  const location = useLocation();
  if (!ready) return <Spinner />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (admin && user.role !== "admin") return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route element={<RequireAuth><Layout /></RequireAuth>}>
        <Route index element={<Browse />} />
        <Route path="items/:id" element={<ItemPage />} />
        <Route path="items/:id/edit" element={<PostItem edit />} />
        <Route path="post" element={<PostItem />} />
        <Route path="mine" element={<MyPosts />} />
        <Route path="claims" element={<Claims />} />
        <Route path="monitoring" element={<RequireAuth admin><Monitoring /></RequireAuth>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
