import React from "react";
import {Navigate,Route,Routes} from "react-router-dom";
import {AuthProvider} from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import AppShell from "./components/AppShell";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import Projects from "./pages/Projects";
import NewProject from "./pages/NewProject";
import ProjectDetail from "./pages/ProjectDetail";
import Models from "./pages/Models";
import Results from "./pages/Results";

class ErrorBoundary extends React.Component<React.PropsWithChildren, {error: Error|null}> {
  state={error:null as Error|null};
  static getDerivedStateFromError(error:Error){return {error};}
  componentDidCatch(error:Error,info:React.ErrorInfo){
    console.error("Frontend runtime error:",error,info);
  }
  render(){
    if(this.state.error){
      return <div className="page">
        <section className="panel">
          <small>FRONTEND ERROR</small>
          <h1>The page could not be rendered</h1>
          <div className="error">{this.state.error.message}</div>
          <p>Open the browser console if you need the full stack trace.</p>
          <button className="button" onClick={()=>window.location.reload()}>Reload</button>
        </section>
      </div>;
    }
    return this.props.children;
  }
}

export default function App(){
  return <ErrorBoundary>
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<Login/>}/>
        <Route path="/register" element={<Register/>}/>
        <Route element={<ProtectedRoute/>}>
          <Route element={<AppShell/>}>
            <Route path="/dashboard" element={<Dashboard/>}/>
            <Route path="/projects" element={<Projects/>}/>
            <Route path="/projects/:id" element={<ProjectDetail/>}/>
            <Route path="/projects/:id/models" element={<Models/>}/>
            <Route path="/models" element={<Models/>}/>
            <Route path="/projects/:projectId/tasks/:taskId" element={<Results/>}/>
            <Route path="/new-project" element={<NewProject/>}/>
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/dashboard" replace/>}/>
      </Routes>
    </AuthProvider>
  </ErrorBoundary>;
}
