# AMD Developer Hackathon: ACT II Submission Guide

This guide details the final submission requirements and steps to push the **InferFlow** project to a public repository for evaluation in **Track 1: Hybrid Token-Efficient Routing Agent**.

---

## 📋 Hackathon Submission Checklist

Ensure you have the following information and files ready before submitting on the Lablab.ai platform:

1. **Public Code Repository**: A link to your GitHub or GitLab repository containing the full codebase.
2. **Polished `README.md`**: Fully detailed overview, ROCm/Instinct stack details, uvicorn/next.js reproduction steps, and performance metrics (already created at root).
3. **Architecture Diagram**: Visualizing routing loops and parallel analysis pipelines (already created as `architecture.drawio` at root).
4. **Copy-pasteable Submission Pitch**: Complete write-up containing project tagline, problem, solution, AMD/ROCm advantage, and future roadmap (already created as `submission_pitch.md` at root).
5. **Team & Infrastructure Setup**: Register your team members and list the hardware/cloud API providers utilized (AMD ROCm, AMD Developer Cloud, Fireworks AI).

---

## 🚀 Step 1: Push Your Code to GitHub or GitLab

We have already initialized your workspace as a git repository and made the initial commit of all files on the `main` branch. Follow these steps to push it online:

### 1. Create a New Repository
- Go to [GitHub](https://github.com/new) or [GitLab](https://gitlab.com/-/projects/new).
- Create a new repository named `inferflow` (or any name you prefer).
- **Important**: Keep it public and **do not** check "Add a README", "Add .gitignore", or "Choose a license" (since we have already added and configured these files locally).

### 2. Run Commands in Your Local Terminal
Open your terminal in the workspace root (`/home/abhishek-vishwakarma/Documents/AMD_Dev`) and run:

```bash
# 1. Link your local repository to the new remote
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/YOUR_REPOSITORY_NAME.git

# 2. Push the committed code on 'main' branch
git push -u origin main
```

---

## 📝 Step 2: Fill Out the Lablab.ai Submission Form

When submitting on your Lablab.ai project dashboard, copy the corresponding sections from [submission_pitch.md](./submission_pitch.md):

* **Project Name**: `InferFlow`
* **Project Tagline**: Use the tagline from `submission_pitch.md`.
* **Problem & Solution**: Copy the "The Problem" and "The Solution" sections.
* **Technology & Infrastructure Stack**: Note that the local routing uses **Gemma 4** (`gemma4:e2b`) accelerated by **AMD ROCm** on local hardware, scales to **AMD Instinct GPUs** in the **AMD Developer Cloud**, and utilizes the **Fireworks AI API** for cloud execution.
* **GitHub Repository URL**: Provide the link of the repository you created in Step 1.
