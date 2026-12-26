"""
Two-Stage Transfer Learning & Evaluation for MobileNetV2 on Indian Food (20 classes).

Stage 1: Freeze convolutional backbone and train a custom classification head.
Stage 2: Unfreeze upper inverted residual blocks (features[14:]) for fine-tuning
         with label smoothing and cosine annealing learning rate schedule.

Outputs:
- models/food_classifier/mobilenet_v2_indian20.pth
- training/artifacts/training_curves.png
- training/artifacts/confusion_matrix.png
- training/artifacts/evaluation_report.json
"""

import argparse
import json
import os
import time
import numpy as np
import torch
import torch.nn as nn
import torchvision.datasets as datasets
import torchvision.models as models
import torchvision.transforms as transforms
from torch.utils.data import DataLoader
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_DATA_DIR = os.path.join(BASE_DIR, "dataset", "indian_food")
DEFAULT_MODEL_OUT = os.path.join(BASE_DIR, "models", "food_classifier", "mobilenet_v2_indian20.pth")
ARTIFACTS_DIR = os.path.join(os.path.dirname(__file__), "artifacts")


def build_model(num_classes: int) -> models.MobileNetV2:
    model = models.mobilenet_v2(weights=models.MobileNet_V2_Weights.IMAGENET1K_V1)
    in_features = model.last_channel
    model.classifier = nn.Sequential(
        nn.Dropout(p=0.30),
        nn.Linear(in_features, 256),
        nn.ReLU(inplace=True),
        nn.Dropout(p=0.20),
        nn.Linear(256, num_classes),
    )
    return model


def set_backbone_trainable(model: models.MobileNetV2, from_layer: int | None) -> None:
    """Freeze all backbone layers if from_layer is None; else unfreeze features[from_layer:]."""
    for param in model.features.parameters():
        param.requires_grad = False
    if from_layer is not None:
        for layer in model.features[from_layer:]:
            for param in layer.parameters():
                param.requires_grad = True
    for param in model.classifier.parameters():
        param.requires_grad = True


def run_epoch(
    model: nn.Module,
    loader: DataLoader,
    criterion: nn.Module,
    device: torch.device,
    optimizer: torch.optim.Optimizer | None = None,
) -> tuple[float, float, float, list[int], list[int]]:
    is_train = optimizer is not None
    model.train() if is_train else model.eval()

    total_loss = 0.0
    top1_correct = 0
    top5_correct = 0
    total_samples = 0
    all_preds: list[int] = []
    all_targets: list[int] = []

    ctx = torch.enable_grad() if is_train else torch.no_grad()
    with ctx:
        for images, targets in loader:
            images = images.to(device)
            targets = targets.to(device)

            if optimizer is not None:
                optimizer.zero_grad()

            outputs = model(images)
            loss = criterion(outputs, targets)

            if optimizer is not None:
                loss.backward()
                optimizer.step()

            bs = targets.size(0)
            total_loss += float(loss.item()) * bs
            total_samples += bs

            _, pred1 = outputs.max(dim=1)
            top1_correct += int((pred1 == targets).sum().item())

            k = min(5, outputs.size(1))
            _, pred5 = outputs.topk(k, dim=1)
            top5_correct += int(pred5.eq(targets.view(-1, 1)).any(dim=1).sum().item())

            if not is_train:
                all_preds.extend(pred1.cpu().tolist())
                all_targets.extend(targets.cpu().tolist())

    avg_loss = total_loss / max(1, total_samples)
    top1_acc = top1_correct / max(1, total_samples)
    top5_acc = top5_correct / max(1, total_samples)
    return avg_loss, top1_acc, top5_acc, all_targets, all_preds


def save_training_curves(history: list[dict], out_path: str) -> None:
    epochs = [h["epoch"] for h in history]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))

    ax1.plot(epochs, [h["train_loss"] for h in history], marker="o", label="Train Loss")
    ax1.plot(epochs, [h["val_loss"] for h in history], marker="s", label="Val Loss")
    ax1.set_title("Cross-Entropy Loss per Epoch")
    ax1.set_xlabel("Epoch")
    ax1.set_ylabel("Loss")
    ax1.grid(alpha=0.3)
    ax1.legend()

    ax2.plot(epochs, [h["train_top1"] * 100 for h in history], marker="o", label="Train Top-1")
    ax2.plot(epochs, [h["val_top1"] * 100 for h in history], marker="s", label="Val Top-1")
    ax2.plot(epochs, [h["val_top5"] * 100 for h in history], marker="^", linestyle="--", label="Val Top-5")
    ax2.set_title("Classification Accuracy (%)")
    ax2.set_xlabel("Epoch")
    ax2.set_ylabel("Accuracy (%)")
    ax2.grid(alpha=0.3)
    ax2.legend()

    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def save_confusion_matrix(y_true: list[int], y_pred: list[int], class_names: list[str], out_path: str) -> None:
    cm = confusion_matrix(y_true, y_pred)
    fig, ax = plt.subplots(figsize=(11, 9))
    im = ax.imshow(cm, interpolation="nearest", cmap="Greens")
    ax.figure.colorbar(im, ax=ax)

    labels = [c.replace("_", " ").title() for c in class_names]
    ax.set(
        xticks=np.arange(len(labels)),
        yticks=np.arange(len(labels)),
        xticklabels=labels,
        yticklabels=labels,
        ylabel="True Food Class",
        xlabel="Predicted Food Class",
        title="MobileNetV2 Indian-20 Test Confusion Matrix",
    )
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor", fontsize=8)
    plt.setp(ax.get_yticklabels(), fontsize=8)

    thresh = cm.max() / 2.0 if cm.size else 0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            if cm[i, j] > 0:
                ax.text(
                    j, i, str(cm[i, j]),
                    ha="center", va="center", fontsize=7,
                    color="white" if cm[i, j] > thresh else "black",
                )

    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def measure_cpu_latency(model: nn.Module, device: torch.device, runs: int = 30) -> float:
    model.eval()
    dummy = torch.randn(1, 3, 224, 224, device=device)
    with torch.no_grad():
        for _ in range(5):
            _ = model(dummy)
        t0 = time.perf_counter()
        for _ in range(runs):
            _ = model(dummy)
        elapsed = time.perf_counter() - t0
    return round((elapsed / runs) * 1000.0, 2)


def main() -> None:
    parser = argparse.ArgumentParser(description="Fine-tune MobileNetV2 on Indian Food-20 dataset.")
    parser.add_argument("--data-dir", default=DEFAULT_DATA_DIR)
    parser.add_argument("--model-out", default=DEFAULT_MODEL_OUT)
    parser.add_argument("--batch-size", type=int, default=48)
    parser.add_argument("--head-epochs", type=int, default=2)
    parser.add_argument("--finetune-epochs", type=int, default=4)
    parser.add_argument("--head-lr", type=float, default=1.5e-3)
    parser.add_argument("--finetune-lr", type=float, default=3e-4)
    args = parser.parse_args()

    torch.manual_seed(42)
    np.random.seed(42)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Training MobileNetV2 on device: {device}")

    train_tf = transforms.Compose([
        transforms.RandomResizedCrop(224, scale=(0.75, 1.0)),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.15),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])
    val_tf = transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])

    train_ds = datasets.ImageFolder(os.path.join(args.data_dir, "train"), transform=train_tf)
    test_ds = datasets.ImageFolder(os.path.join(args.data_dir, "test"), transform=val_tf)
    class_names = train_ds.classes
    print(f"Classes ({len(class_names)}): {class_names}")
    print(f"Train samples: {len(train_ds)} | Validation/Test samples: {len(test_ds)}")

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, num_workers=0)
    test_loader = DataLoader(test_ds, batch_size=args.batch_size, shuffle=False, num_workers=0)

    model = build_model(len(class_names)).to(device)
    criterion = nn.CrossEntropyLoss(label_smoothing=0.05)

    os.makedirs(os.path.dirname(args.model_out), exist_ok=True)
    os.makedirs(ARTIFACTS_DIR, exist_ok=True)

    history: list[dict] = []
    best_val_acc = 0.0
    best_targets: list[int] = []
    best_preds: list[int] = []
    epoch_counter = 0

    # Stage 1: Head warmup
    set_backbone_trainable(model, from_layer=None)
    opt_head = torch.optim.AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=args.head_lr, weight_decay=1e-4)
    sched_head = torch.optim.lr_scheduler.CosineAnnealingLR(opt_head, T_max=max(1, args.head_epochs))

    for _ in range(args.head_epochs):
        epoch_counter += 1
        t0 = time.perf_counter()
        tr_loss, tr_acc1, tr_acc5, _, _ = run_epoch(model, train_loader, criterion, device, opt_head)
        sched_head.step()
        val_loss, val_acc1, val_acc5, y_true, y_pred = run_epoch(model, test_loader, criterion, device)
        dt = time.perf_counter() - t0
        print(
            f"[Stage 1 | Epoch {epoch_counter}] "
            f"train_loss={tr_loss:.4f} train_top1={tr_acc1*100:.2f}% | "
            f"val_loss={val_loss:.4f} val_top1={val_acc1*100:.2f}% val_top5={val_acc5*100:.2f}% ({dt:.1f}s)"
        )
        history.append({
            "epoch": epoch_counter, "stage": "head_warmup",
            "train_loss": round(tr_loss, 4), "train_top1": round(tr_acc1, 4),
            "val_loss": round(val_loss, 4), "val_top1": round(val_acc1, 4), "val_top5": round(val_acc5, 4),
        })
        if val_acc1 >= best_val_acc:
            best_val_acc = val_acc1
            best_targets, best_preds = y_true, y_pred
            torch.save({
                "architecture": "mobilenet_v2",
                "classes": class_names,
                "state_dict": model.state_dict(),
                "best_val_top1": round(val_acc1, 4),
                "best_val_top5": round(val_acc5, 4),
                "epoch": epoch_counter,
            }, args.model_out)

    # Stage 2: Fine-tune upper MobileNetV2 blocks (features[14:])
    set_backbone_trainable(model, from_layer=14)
    opt_ft = torch.optim.AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=args.finetune_lr, weight_decay=1e-4)
    sched_ft = torch.optim.lr_scheduler.CosineAnnealingLR(opt_ft, T_max=max(1, args.finetune_epochs))

    for _ in range(args.finetune_epochs):
        epoch_counter += 1
        t0 = time.perf_counter()
        tr_loss, tr_acc1, tr_acc5, _, _ = run_epoch(model, train_loader, criterion, device, opt_ft)
        sched_ft.step()
        val_loss, val_acc1, val_acc5, y_true, y_pred = run_epoch(model, test_loader, criterion, device)
        dt = time.perf_counter() - t0
        print(
            f"[Stage 2 | Epoch {epoch_counter}] "
            f"train_loss={tr_loss:.4f} train_top1={tr_acc1*100:.2f}% | "
            f"val_loss={val_loss:.4f} val_top1={val_acc1*100:.2f}% val_top5={val_acc5*100:.2f}% ({dt:.1f}s)"
        )
        history.append({
            "epoch": epoch_counter, "stage": "fine_tune",
            "train_loss": round(tr_loss, 4), "train_top1": round(tr_acc1, 4),
            "val_loss": round(val_loss, 4), "val_top1": round(val_acc1, 4), "val_top5": round(val_acc5, 4),
        })
        if val_acc1 >= best_val_acc:
            best_val_acc = val_acc1
            best_targets, best_preds = y_true, y_pred
            torch.save({
                "architecture": "mobilenet_v2",
                "classes": class_names,
                "state_dict": model.state_dict(),
                "best_val_top1": round(val_acc1, 4),
                "best_val_top5": round(val_acc5, 4),
                "epoch": epoch_counter,
            }, args.model_out)

    # Load best checkpoint for final latency & classification metrics
    best_ckpt = torch.load(args.model_out, map_location=device, weights_only=False)
    model.load_state_dict(best_ckpt["state_dict"])
    latency_ms = measure_cpu_latency(model, device)

    cls_report = classification_report(
        best_targets,
        best_preds,
        target_names=class_names,
        output_dict=True,
        zero_division=0,
    )
    save_training_curves(history, os.path.join(ARTIFACTS_DIR, "training_curves.png"))
    save_confusion_matrix(best_targets, best_preds, class_names, os.path.join(ARTIFACTS_DIR, "confusion_matrix.png"))

    report = {
        "model": "MobileNetV2 (Two-Stage Transfer Learning)",
        "dataset": "rajistics/indian_food_images (20 classes)",
        "train_samples": len(train_ds),
        "test_samples": len(test_ds),
        "best_val_top1": best_ckpt["best_val_top1"],
        "best_val_top5": best_ckpt["best_val_top5"],
        "best_epoch": best_ckpt["epoch"],
        "macro_f1": round(float(cls_report["macro avg"]["f1-score"]), 4),
        "weighted_f1": round(float(cls_report["weighted avg"]["f1-score"]), 4),
        "cpu_latency_ms": latency_ms,
        "checkpoint_path": args.model_out,
        "history": history,
        "per_class": {
            c: {
                "precision": round(float(cls_report[c]["precision"]), 4),
                "recall": round(float(cls_report[c]["recall"]), 4),
                "f1": round(float(cls_report[c]["f1-score"]), 4),
                "support": int(cls_report[c]["support"]),
            }
            for c in class_names
        },
    }
    report_path = os.path.join(ARTIFACTS_DIR, "evaluation_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(
        f"\nTraining Complete! Best Top-1: {report['best_val_top1']*100:.2f}% | "
        f"Top-5: {report['best_val_top5']*100:.2f}% | Macro F1: {report['macro_f1']:.4f} | "
        f"CPU Latency: {latency_ms} ms/crop"
    )
    print(f"Saved model: {args.model_out}")
    print(f"Saved artifacts to: {ARTIFACTS_DIR}")


if __name__ == "__main__":
    main()
