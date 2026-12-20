# Schematics: 00-start-here

Diagrams are Mermaid, so GitHub renders them inline below. Each also has a rendered `.svg` next to its
`.mmd` source. The current `.svg` files were redrawn by hand and are the ones to keep; `python3 scripts/build_schematics.py --overwrite-svgs` would replace them with the Mermaid look.

## Four projects, one service

projects/01 to 04. The pipeline in project 01 publishes a signed image. Project 02 runs it on AWS with Terraform and project 03 on Kubernetes with Argo CD. Both expose /metrics, which project 04 turns into SLO burn-rate alerts that page the on-call engineer, who rolls back or fixes forward.

```mermaid
%% title: Four projects, one service
%% headline: From commit to on-call in four connected projects
%% takeaway: One signed image is built once, deployed two ways, and watched against SLOs.
%% legend: entry=People,guard=Pipelines,data=Artifact,app=Kubernetes delivery,cloud=AWS,obs=Observability,alert=Alerting
%% caption: projects/01 to 04. The pipeline in project 01 publishes a signed image. Project 02 runs it on AWS with Terraform and project 03 on Kubernetes with Argo CD. Both expose /metrics, which project 04 turns into SLO burn-rate alerts that page the on-call engineer, who rolls back or fixes forward.
flowchart TB
  dev(["Developer<br/>git push / pull request"])

  subgraph P1["01 Secure CI/CD"]
    ci["GitHub Actions<br/>lint, test, scan, SBOM"]
    img[("Signed image<br/>ghcr.io, tag sha-...")]
    ci --> img
  end

  dev --> ci

  subgraph P2["02 AWS with Terraform"]
    tf["plan on pull request<br/>apply via protected environment"]
    aws["VPC, ALB, ECS Fargate<br/>autoscaling, alarms"]
    tf --> aws
  end

  subgraph P3["03 Kubernetes GitOps"]
    pr["Promotion pull request<br/>verifies the signature<br/>pins the digest"]
    argo["Argo CD<br/>dev auto sync, prod manual"]
    k8s["Hardened pods<br/>NetworkPolicy, HPA, PDB"]
    pr --> argo --> k8s
  end

  img -->|"image tag"| tf
  img -->|"image tag"| pr

  subgraph P4["04 Observability and SLOs"]
    prom["Prometheus<br/>burn-rate alert rules"]
    am["Alertmanager<br/>page or ticket"]
    gr["Grafana dashboard"]
    prom --> am
    prom --> gr
  end

  aws -.->|"/metrics"| prom
  k8s -.->|"/metrics"| prom

  oncall(["On-call engineer<br/>runbook, then postmortem"])
  am --> oncall
  oncall -.->|"roll back or fix"| dev

    classDef entry fill:#E0E7FF,stroke:#4F46E5,stroke-width:2.5px,color:#1E1B4B
    classDef app fill:#DBEAFE,stroke:#2563EB,stroke-width:2.5px,color:#0B2A5B
    classDef guard fill:#CCFBF1,stroke:#0D9488,stroke-width:2.5px,color:#04443F
    classDef data fill:#FEF3C7,stroke:#D97706,stroke-width:2.5px,color:#5B3300
    classDef obs fill:#EDE9FE,stroke:#7C3AED,stroke-width:2.5px,color:#2E1065
    classDef alert fill:#FFE4E6,stroke:#E11D48,stroke-width:2.5px,color:#6B0A20
    classDef ok fill:#DCFCE7,stroke:#16A34A,stroke-width:2.5px,color:#052E16
    classDef cloud fill:#FFEDD5,stroke:#EA580C,stroke-width:2.5px,color:#431407
    classDef neutral fill:#F1F5F9,stroke:#64748B,stroke-width:2.5px,color:#0F172A
    class dev,oncall entry
    class ci,tf,pr guard
    class img data
    class aws cloud
    class argo,k8s app
    class prom,gr obs
    class am alert
```

[SVG](00-end-to-end.svg) · [source](00-end-to-end.mmd)

## Eight components, one lifecycle

projects/01 to 08 as stages of one software delivery lifecycle. 01, 02, 03, 04 and 08 follow the same service. 05, 06 and 07 cover their stage with their own service. FutIn runs stages 2, 3, 5, 7 and 8 on a real product, in its own adjusted versions.

```mermaid
%% title: Eight components, one lifecycle
%% headline: From an idea to a recovered incident, and back to the next change
%% takeaway: The image built in 01 is the one 08 puts back after a disaster.
%% legend: entry=Start,guard=Build,cloud=Infrastructure,app=Release,obs=Observe,data=Resilience,alert=Failure,ok=Recovery
%% caption: projects/01 to 08 as stages of one software delivery lifecycle. 01, 02, 03, 04 and 08 follow the same service. 05, 06 and 07 cover their stage with their own service. FutIn runs stages 2, 3, 5, 7 and 8 on a real product, in its own adjusted versions.
flowchart LR
    s6(["1 Start · 06<br/>service template, policies"]) --> s1["2 Build · 01<br/>test, scan, sign"]
    s1 --> s2["3 Provision · 02<br/>Terraform, Ansible"]
    s2 --> s3["4 Release · 03<br/>promote the digest"]
    s3 --> s4["5 Observe · 04<br/>SLOs, alerts, traces"]
    s4 --> s5["6 Stay up · 05<br/>retries, fallback"]
    s5 --> s7["7 Rehearse · 07<br/>chaos, game days"]
    s7 --> s8(["8 Recover · 08<br/>rebuild, restore, postmortem"])
    s8 -.->|"postmortem actions"| s6

    classDef entry fill:#EEF2FF,stroke:#6366F1,stroke-width:2.5px,color:#1E1B4B
    classDef guard fill:#E3F8F3,stroke:#0D9488,stroke-width:2.5px,color:#053F3A
    classDef cloud fill:#FFEEDC,stroke:#EA580C,stroke-width:2.5px,color:#431407
    classDef app fill:#E6F0FF,stroke:#2563EB,stroke-width:2.5px,color:#0B2A5B
    classDef obs fill:#F1EAFE,stroke:#7C3AED,stroke-width:2.5px,color:#2E1065
    classDef data fill:#FFF4D6,stroke:#D97706,stroke-width:2.5px,color:#4D2B00
    classDef alert fill:#FFE8EC,stroke:#E11D48,stroke-width:2.5px,color:#6B0A20
    classDef ok fill:#E2F8E8,stroke:#16A34A,stroke-width:2.5px,color:#06361A
    class s6 entry
    class s1 guard
    class s2 cloud
    class s3 app
    class s4 obs
    class s5 data
    class s7 alert
    class s8 ok
```

[SVG](01-lifecycle.svg) · [source](01-lifecycle.mmd)
