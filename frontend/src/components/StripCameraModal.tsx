import React, { useRef, useState } from "react";
import { Camera, Upload, X } from "lucide-react";

import { useDialogFocus } from "./useDialogFocus";

interface StripCameraModalProps {
  medicineName: string;
  onSavePhoto: (dataUrl: string) => void;
  onClose: () => void;
}

export const StripCameraModal: React.FC<StripCameraModalProps> = ({
  medicineName,
  onSavePhoto,
  onClose,
}) => {
  const dialog = useDialogFocus(onClose);
  const fileRef = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<string | null>(null);

  const handleFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        setPreview(reader.result);
      }
    };
    reader.readAsDataURL(file);
  };

  return (
    <div
      ref={dialog}
      role="dialog"
      aria-modal="true"
      aria-label="Medicine Strip Photo"
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(17, 24, 39, 0.78)",
        zIndex: 70,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 16,
      }}
    >
      <div className="card" style={{ width: "100%", maxWidth: 440 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
          <h3 style={{ margin: 0, fontSize: "1.3rem" }}>
            पत्ता दिखाएँ • Show Strip ({medicineName})
          </h3>
          <button type="button" className="btn btn-soft" style={{ minHeight: 40, padding: 8 }} onClick={onClose}>
            <X size={20} /> बंद • Close
          </button>
        </div>
        <p style={{ marginTop: 0, color: "#374151" }}>
          दवाई की स्पेलिंग पक्की करने के लिए पत्ते की फोटो लें या अपलोड करें।
          <br />
          Take or upload a photo of the tablet strip to confirm spelling.
        </p>

        <input
          ref={fileRef}
          type="file"
          accept="image/*"
          capture="environment"
          style={{ display: "none" }}
          onChange={handleFile}
        />

        {preview && (
          <img
            src={preview}
            alt="Medicine strip preview"
            style={{
              width: "100%",
              maxHeight: 200,
              objectFit: "cover",
              borderRadius: 12,
              border: "2px solid #0f5c54",
              marginBottom: 12,
            }}
          />
        )}

        <div style={{ display: "grid", gap: 10 }}>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => fileRef.current?.click()}
          >
            <Camera size={22} />
            <div className="bilingual-btn">
              <span className="bilingual-hi">कैमरा खोलें / फोटो चुनें</span>
              <span className="bilingual-en">Open Camera / Upload Strip Photo</span>
            </div>
          </button>

          {preview && (
            <button
              type="button"
              className="btn btn-success"
              onClick={() => onSavePhoto(preview)}
            >
              <Upload size={20} />
              <span>फोटो सेव करें • Save Strip Photo</span>
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
