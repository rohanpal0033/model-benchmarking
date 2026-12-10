import base64, json, sys

code = """flowchart TD
    %% Styling
    classDef global fill:#6c5ce7,stroke:#fff,stroke-width:2px,color:#fff
    classDef project fill:#0984e3,stroke:#fff,stroke-width:2px,color:#fff
    classDef process fill:#00b894,stroke:#fff,stroke-width:2px,color:#fff
    classDef data fill:#fdcb6e,stroke:#fff,stroke-width:2px,color:#2d3436
    
    Start((User Login)) --> Dash[Dashboard / Select Project]
    
    %% Global Model Directory
    subgraph Global [Global Scope]
        MD[Model Directory Page]:::global
        DB[(Model Registry DB)]:::data
        MD -- "1. Upload .pth Checkpoint" --> DB
        MD -- "View Stats & Rankings" --> DB
        MD -- "Delete Model (Checks Ownership)" --> DB
    end
    
    Dash -->|Sidebar| MD
    Dash -->|Navigate| TB[Task Builder]:::project
    
    %% Task Builder
    subgraph Builder [Project Scope: Task Builder]
        TB --> Type{Select Task Type}
        Type -- "Model vs Model" --> UploadBench[Upload Benchmark .zip\nUpload Ground Truth .json]:::project
        Type -- "Model vs Human" --> SelectDS[Select/Create Dataset]:::project
        
        UploadBench --> PickModels[Select Models]:::project
        PickModels -. "Fetch Global Models" .-> DB
        
        PickModels -- "A. Select Existing Model" --> Ready[UI: ✓ Model Ready\n(File Upload Hidden)]:::process
        PickModels -- "B. + Add New Model" --> Inline[Inline .pth Upload]:::process
        Inline -. "Saves to Global Registry" .-> DB
    end
    
    Ready --> Run[Run Benchmark]:::process
    Inline --> Run
    
    %% Backend Execution
    subgraph Backend [Backend Inference Engine]
        Run --> Validate[Security & Validation]:::process
        Validate -- "Verify Ownership\n(Ignores Project ID)" --> Fetch[Fetch .pth Checkpoints]:::process
        Fetch --> Infer[Run Object Detection Inference]:::process
        Infer --> Score[Calculate Metrics against Ground Truth\n(Precision, Recall, IoU, Events)]:::process
        Score -. "Update Ranks, Inference Time, & Date" .-> DB
    end
    
    Score --> Output[Generate Reports]:::process
    
    %% Output
    subgraph Results [Task Results]
        Output --> Dashboard[Task Dashboard]:::project
        Dashboard --> CSV[Download CSV/Excel/PDF]:::data
        Dashboard --> Playback[Visual Frame Playback]:::data
    end"""

state = {
    "code": code,
    "mermaid": '{"theme":"default"}',
    "autoSync": True,
    "updateDiagram": True
}
json_state = json.dumps(state)
b64 = base64.urlsafe_b64encode(json_state.encode('utf-8')).decode('utf-8')
print("https://mermaid.live/edit#" + b64)
print("https://mermaid.ink/img/" + b64)
