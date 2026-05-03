---
name: Kafka Publish Script
overview: Create a Python script that reads store IDs from a text file and sequentially invokes the publishToKafka API endpoint for each store, logging results to both a CSV file and a log file.
todos: []
---

# Kafka Publish API Script

## Overview

Create a Python script `OEArm2Caspr.py` that reads store IDs from an input file and sequentially calls the `publishToKafka` API endpoint for each store.

## Implementation Details

### File Structure

- **Script**: `pyutils/OEArm2Caspr.py` - Main script file
- **Input**: `pyutils/OEArm2Caspr/input.txt` - Text file with one store ID per line
- **Output**: 
- CSV file: `publishToKafka_results_{timestamp}.csv` - Contains store ID, status, response details
- Log file: `publishToKafka_{timestamp}.log` - Detailed execution logs

### Key Components

1. **Input Reading**: Read store IDs from `input.txt` (one per line), similar to other scripts in the codebase

2. **API Configuration**:

- Endpoint: `https://grm-az.prod.walmart.com/grm-app/grmservices/Adminpage/publishToKafka`
- Headers:
- `Accept: application/json`
- `WM_CONSUMER.TENANT_ID: 0`
- `Content-Type: application/json`
- `WM_CONSUMER.VERTICAL_ID: 2`
- Payload format: `{"payload": [{"globalStoreId": "<store_id>"}]}`

3. **Sequential Execution**: 

- Process stores one at a time (no multithreading)
- Use `requests` library for HTTP calls
- Include timeout handling (e.g., 45 seconds)

4. **Error Handling**:

- Handle network errors, timeouts, and HTTP errors
- Continue processing remaining stores even if one fails
- Log all errors with details

5. **Output**:

- CSV columns: `store_id`, `status_code`, `success`, `response_message`, `timestamp`
- Log file with INFO/ERROR level logging for each API call

6. **Logging Setup**:

- Use Python `logging` module
- Timestamp-based log file naming (format: `%d%b_%H:%M:%S`)
- Log each API call with request/response details

### Dependencies

- Uses existing dependencies from `requirements.txt`: `requests`, `pandas`, `tqdm`
- No additional dependencies needed

### Execution Flow

1. Read store IDs from `input.txt`
2. For each store ID:

- Construct API payload with `globalStoreId`
- Make POST request to API endpoint
- Log request and response
- Record result in CSV

3. Generate summary statistics (total stores, successful, failed)