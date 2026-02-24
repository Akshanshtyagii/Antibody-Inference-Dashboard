import { useState } from "react";
import {
  Alert,
  AppBar,
  Box,
  Button,
  Container,
  CssBaseline,
  FormControl,
  InputLabel,
  LinearProgress,
  MenuItem,
  Paper,
  Select,
  Tab,
  Tabs,
  TextField,
  Toolbar,
  Typography,
  Grid,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Chip,
} from "@mui/material";
import axios from "axios";

type ModelType = "DeepViscosity" | "deepStabP";

interface ManualFormState {
  antibodyId: string;
  heavyChain: string;
  lightChain: string;
  model: ModelType;
}

interface ViscosityResult {
  antibody_id: string;
  predicted_class: "LOW" | "HIGH";
  score?: number;
  metadata: {
    latency_ms: number;
    model_version: string;
    model_name: string;
  };
}

interface StabilityResult {
  antibody_id: string;
  stability_score: number;
  metadata: {
    latency_ms: number;
    model_version: string;
    model_name: string;
  };
}

interface BatchItem {
  antibody_id: string;
  heavy_chain: string;
  light_chain: string;
  result: Record<string, unknown>;
}

interface BatchResponse {
  model_name: string;
  model_version: string;
  total_items: number;
  processed_items: number;
  latency_ms: number;
  results: BatchItem[];
}

const aminoAcids = "ACDEFGHIKLMNPQRSTVWY";

const API_BASE =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8001";

function isValidSequence(seq: string): boolean {
  if (!seq.trim()) return false;
  const upper = seq.trim().toUpperCase();
  for (const ch of upper) {
    if (!aminoAcids.includes(ch)) return false;
  }
  return true;
}

function App() {
  const [tab, setTab] = useState<"manual" | "csv">("manual");
  const [manual, setManual] = useState<ManualFormState>({
    antibodyId: "",
    heavyChain: "",
    lightChain: "",
    model: "DeepViscosity",
  });
  const [manualErrors, setManualErrors] = useState<Record<string, string>>({});
  const [manualLoading, setManualLoading] = useState(false);
  const [manualResult, setManualResult] = useState<
    ViscosityResult | StabilityResult | null
  >(null);
  const [manualErrorMessage, setManualErrorMessage] = useState<string | null>(
    null,
  );

  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvModel, setCsvModel] = useState<ModelType>("DeepViscosity");
  const [csvLoading, setCsvLoading] = useState(false);
  const [csvErrorMessage, setCsvErrorMessage] = useState<string | null>(null);
  const [csvResult, setCsvResult] = useState<BatchResponse | null>(null);

  const handleManualChange = (field: keyof ManualFormState, value: string) => {
    setManual((prev) => ({ ...prev, [field]: value }));
    setManualErrors((prev) => ({ ...prev, [field]: "" }));
  };

  const validateManual = (): boolean => {
    const errors: Record<string, string> = {};
    if (!manual.antibodyId.trim()) {
      errors.antibodyId = "Antibody ID is required";
    }
    if (!isValidSequence(manual.heavyChain)) {
      errors.heavyChain =
        "Heavy chain is required and must contain only valid amino acid letters";
    }
    if (!isValidSequence(manual.lightChain)) {
      errors.lightChain =
        "Light chain is required and must contain only valid amino acid letters";
    }
    setManualErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleManualSubmit = async () => {
    if (!validateManual()) return;
    setManualLoading(true);
    setManualErrorMessage(null);
    setManualResult(null);

    try {
      const body = {
        antibody_id: manual.antibodyId.trim(),
        heavy_chain: manual.heavyChain.trim().toUpperCase(),
        light_chain: manual.lightChain.trim().toUpperCase(),
      };
      const endpoint =
        manual.model === "DeepViscosity"
          ? "/predict/viscosity"
          : "/predict/stability";

      const resp = await axios.post(`${API_BASE}${endpoint}`, body);
      setManualResult(resp.data);
    } catch (err: any) {
      const msg =
        err.response?.data?.detail ??
        err.message ??
        "Unknown error during prediction";
      setManualErrorMessage(String(msg));
    } finally {
      setManualLoading(false);
    }
  };

  const handleCsvSubmit = async () => {
    if (!csvFile) {
      setCsvErrorMessage("Please select a CSV file first");
      return;
    }
    setCsvLoading(true);
    setCsvErrorMessage(null);
    setCsvResult(null);

    try {
      const form = new FormData();
      form.append("file", csvFile);
      const modelParam = csvModel === "DeepViscosity" ? "viscosity" : "stability";

      const resp = await axios.post(
        `${API_BASE}/predict/batch?model_name=${modelParam}`,
        form,
        {
          headers: { "Content-Type": "multipart/form-data" },
        },
      );
      setCsvResult(resp.data);
    } catch (err: any) {
      const msg =
        err.response?.data?.detail ??
        err.message ??
        "Unknown error during batch prediction";
      setCsvErrorMessage(String(msg));
    } finally {
      setCsvLoading(false);
    }
  };

  const downloadTemplate = () => {
    const content =
      "antibody_id,heavy_chain,light_chain\nAB123,EVQLVESGGGLVQPGGSLRLS,DIQMTQSPSSLSASVGDRVTIT\n";
    const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "antibody_batch_template.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const renderManualResult = () => {
    if (!manualResult) return null;
    const base = manualResult as any;
    const isViscosity = "predicted_class" in base;

    return (
      <Box mt={3}>
        <Typography variant="h6" gutterBottom>
          Prediction Result
        </Typography>
        <Paper variant="outlined">
          <Box p={2}>
            <Grid container spacing={2}>
              <Grid item xs={12} sm={6}>
                <Typography variant="subtitle2">Antibody ID</Typography>
                <Typography>{base.antibody_id}</Typography>
              </Grid>
              <Grid item xs={12} sm={6}>
                <Typography variant="subtitle2">Model</Typography>
                <Typography>
                  {base.metadata.model_name} (v{base.metadata.model_version})
                </Typography>
              </Grid>
              <Grid item xs={12} sm={4}>
                <Typography variant="subtitle2">Latency</Typography>
                <Typography>{base.metadata.latency_ms.toFixed(1)} ms</Typography>
              </Grid>
              {isViscosity ? (
                <>
                  <Grid item xs={12} sm={4}>
                    <Typography variant="subtitle2">Viscosity Class</Typography>
                    <Chip
                      label={base.predicted_class}
                      color={base.predicted_class === "HIGH" ? "error" : "success"}
                    />
                  </Grid>
                  <Grid item xs={12} sm={4}>
                    <Typography variant="subtitle2">Score</Typography>
                    <Typography>
                      {base.score != null ? base.score.toFixed(3) : "N/A"}
                    </Typography>
                  </Grid>
                </>
              ) : (
                <Grid item xs={12} sm={4}>
                  <Typography variant="subtitle2">Stability (Tm)</Typography>
                  <Typography>{base.stability_score.toFixed(2)}</Typography>
                </Grid>
              )}
            </Grid>
          </Box>
        </Paper>
      </Box>
    );
  };

  const renderCsvResult = () => {
    if (!csvResult) return null;
    return (
      <Box mt={3}>
        <Typography variant="h6" gutterBottom>
          Batch Results
        </Typography>
        <Typography variant="body2" gutterBottom>
          Model: {csvResult.model_name} (v{csvResult.model_version}) •{" "}
          Processed {csvResult.processed_items}/{csvResult.total_items} items •{" "}
          Total latency: {csvResult.latency_ms.toFixed(1)} ms
        </Typography>
        <Paper variant="outlined">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Antibody ID</TableCell>
                <TableCell>Heavy Chain</TableCell>
                <TableCell>Light Chain</TableCell>
                <TableCell>Result</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {csvResult.results.map((item) => (
                <TableRow key={item.antibody_id}>
                  <TableCell>{item.antibody_id}</TableCell>
                  <TableCell>{item.heavy_chain}</TableCell>
                  <TableCell>{item.light_chain}</TableCell>
                  <TableCell>
                    {Object.entries(item.result).map(([k, v]) => (
                      <Box key={k}>
                        <strong>{k}:</strong> {String(v)}
                      </Box>
                    ))}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Paper>
      </Box>
    );
  };

  return (
    <>
      <CssBaseline />
      <AppBar position="static" color="primary">
        <Toolbar>
          <Typography variant="h6" sx={{ flexGrow: 1 }}>
            Antibody Inference Dashboard
          </Typography>
          <Typography variant="body2">
            DeepViscosity &amp; deepStabP
          </Typography>
        </Toolbar>
      </AppBar>
      <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
        <Paper elevation={2}>
          <Box p={3}>
            <Tabs
              value={tab}
              onChange={(_, v) => setTab(v)}
              aria-label="input mode tabs"
            >
              <Tab label="Manual Input" value="manual" />
              <Tab label="CSV Batch Upload" value="csv" />
            </Tabs>
            <Box mt={3}>
              {tab === "manual" && (
                <>
                  {manualLoading && <LinearProgress />}
                  <Grid container spacing={2}>
                    <Grid item xs={12} md={6}>
                      <TextField
                        label="Antibody ID"
                        fullWidth
                        value={manual.antibodyId}
                        onChange={(e) =>
                          handleManualChange("antibodyId", e.target.value)
                        }
                        error={Boolean(manualErrors.antibodyId)}
                        helperText={manualErrors.antibodyId}
                        margin="normal"
                      />
                      <TextField
                        label="Heavy Chain Sequence"
                        fullWidth
                        multiline
                        minRows={3}
                        value={manual.heavyChain}
                        onChange={(e) =>
                          handleManualChange("heavyChain", e.target.value)
                        }
                        error={Boolean(manualErrors.heavyChain)}
                        helperText={
                          manualErrors.heavyChain ??
                          "Allowed amino acids: " + aminoAcids
                        }
                        margin="normal"
                      />
                      <TextField
                        label="Light Chain Sequence"
                        fullWidth
                        multiline
                        minRows={3}
                        value={manual.lightChain}
                        onChange={(e) =>
                          handleManualChange("lightChain", e.target.value)
                        }
                        error={Boolean(manualErrors.lightChain)}
                        helperText={
                          manualErrors.lightChain ??
                          "Allowed amino acids: " + aminoAcids
                        }
                        margin="normal"
                      />
                    </Grid>
                    <Grid item xs={12} md={6}>
                      <FormControl fullWidth margin="normal">
                        <InputLabel id="model-label">Model</InputLabel>
                        <Select
                          labelId="model-label"
                          label="Model"
                          value={manual.model}
                          onChange={(e) =>
                            handleManualChange(
                              "model",
                              e.target.value as ModelType,
                            )
                          }
                        >
                          <MenuItem value="DeepViscosity">
                            DeepViscosity (viscosity class)
                          </MenuItem>
                          <MenuItem value="deepStabP">
                            deepStabP (thermal stability)
                          </MenuItem>
                        </Select>
                      </FormControl>
                      <Box mt={2}>
                        <Typography variant="subtitle1" gutterBottom>
                          Required Input Schema
                        </Typography>
                        <Typography variant="body2">
                          <strong>Fields:</strong> antibody_id, heavy_chain,
                          light_chain
                          <br />
                          <strong>Validation:</strong> all fields required, heavy
                          and light chains must be non-empty and only contain
                          allowed amino acid characters ({aminoAcids}).
                        </Typography>
                      </Box>
                      <Box mt={3}>
                        <Button
                          variant="contained"
                          color="primary"
                          onClick={handleManualSubmit}
                          disabled={manualLoading}
                        >
                          Run Prediction
                        </Button>
                      </Box>
                    </Grid>
                  </Grid>
                  {manualErrorMessage && (
                    <Box mt={2}>
                      <Alert severity="error">{manualErrorMessage}</Alert>
                    </Box>
                  )}
                  {renderManualResult()}
                </>
              )}
              {tab === "csv" && (
                <>
                  {csvLoading && <LinearProgress />}
                  <Grid container spacing={2}>
                    <Grid item xs={12} md={6}>
                      <FormControl fullWidth margin="normal">
                        <InputLabel id="csv-model-label">Model</InputLabel>
                        <Select
                          labelId="csv-model-label"
                          label="Model"
                          value={csvModel}
                          onChange={(e) =>
                            setCsvModel(e.target.value as ModelType)
                          }
                        >
                          <MenuItem value="DeepViscosity">
                            DeepViscosity (viscosity class)
                          </MenuItem>
                          <MenuItem value="deepStabP">
                            deepStabP (thermal stability)
                          </MenuItem>
                        </Select>
                      </FormControl>
                      <Box mt={2}>
                        <Button variant="outlined" onClick={downloadTemplate}>
                          Download CSV Template
                        </Button>
                      </Box>
                      <Box mt={2}>
                        <Typography variant="subtitle1">
                          CSV Format Requirements
                        </Typography>
                        <Typography variant="body2">
                          Header must be exactly:
                          <br />
                          <code>antibody_id,heavy_chain,light_chain</code>
                          <br />
                          Sequences must be non-empty and contain only allowed
                          amino acids ({aminoAcids}). Batch size is limited by
                          the backend configuration.
                        </Typography>
                      </Box>
                    </Grid>
                    <Grid item xs={12} md={6}>
                      <Box mt={2}>
                        <Button
                          variant="contained"
                          component="label"
                          disabled={csvLoading}
                        >
                          Select CSV File
                          <input
                            type="file"
                            hidden
                            accept=".csv,text/csv"
                            onChange={(e) =>
                              setCsvFile(
                                e.target.files && e.target.files[0]
                                  ? e.target.files[0]
                                  : null,
                              )
                            }
                          />
                        </Button>
                        {csvFile && (
                          <Typography variant="body2" mt={1}>
                            Selected: {csvFile.name}
                          </Typography>
                        )}
                      </Box>
                      <Box mt={3}>
                        <Button
                          variant="contained"
                          color="primary"
                          onClick={handleCsvSubmit}
                          disabled={csvLoading || !csvFile}
                        >
                          Run Batch Prediction
                        </Button>
                      </Box>
                    </Grid>
                  </Grid>
                  {csvErrorMessage && (
                    <Box mt={2}>
                      <Alert severity="error">{csvErrorMessage}</Alert>
                    </Box>
                  )}
                  {renderCsvResult()}
                </>
              )}
            </Box>
          </Box>
        </Paper>
      </Container>
    </>
  );
}

export default App;
