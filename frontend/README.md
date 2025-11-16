# Video Editing Platform - Frontend

React-based frontend application for the Video Intelligent Editing Platform. This application provides a user-friendly interface for uploading videos, analyzing them with AI, and viewing the synthesized results.

## Features

- **Video Upload**: Drag-and-drop or browse to upload videos (MP4, MOV, AVI) up to 5GB
- **AI Analysis**: Specify analysis dimensions to extract specific video segments using Amazon Bedrock Nova Pro
- **Real-time Progress**: Track upload, analysis, extraction, and synthesis progress with live updates
- **Video Playback**: View synthesized videos with full playback controls powered by Video.js
- **Responsive Design**: Optimized for desktop browsers with modern UI/UX

## Technology Stack

- React 18 with TypeScript
- Video.js for video playback
- Axios for API communication with retry logic
- React Context API for state management
- CSS Modules for component styling

## Project Structure

```
src/
├── components/          # React components
│   ├── VideoUploader.tsx    # File upload with drag-and-drop
│   ├── AnalysisForm.tsx     # Analysis dimension input
│   ├── ProgressTracker.tsx  # Real-time status monitoring
│   ├── VideoPlayer.tsx      # Video.js player integration
│   └── ErrorBoundary.tsx    # Error handling wrapper
├── context/            # React Context for state management
│   └── JobContext.tsx       # Global job state provider
├── services/           # API service layer
│   └── api.ts              # Backend API client
├── types/              # TypeScript type definitions
│   └── index.ts            # Shared interfaces
├── styles/             # CSS stylesheets
│   ├── App.css
│   ├── VideoUploader.css
│   ├── AnalysisForm.css
│   ├── ProgressTracker.css
│   └── VideoPlayer.css
├── App.tsx             # Main application component
├── index.tsx           # Application entry point
└── index.css           # Global styles
```

## Getting Started

### Prerequisites

- Node.js 16+ and npm
- Backend API deployed and running (see main README)

### Installation

```bash
npm install
```

### Configuration

1. Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```

2. Update the `.env` file with your API endpoint (obtained from CDK deployment):
```env
REACT_APP_API_ENDPOINT=https://your-api-gateway-url.execute-api.us-east-1.amazonaws.com/prod
REACT_APP_AWS_REGION=us-east-1
REACT_APP_MAX_VIDEO_SIZE_GB=5
REACT_APP_STATUS_POLLING_INTERVAL_MS=2000
REACT_APP_SUPPORTED_VIDEO_FORMATS=video/mp4,video/quicktime,video/x-msvideo
```

### Development

Start the development server:
```bash
npm start
```

The application will open at [http://localhost:3000](http://localhost:3000).

### Build

Create a production build:
```bash
npm run build
```

The build output will be in the `build/` directory, ready for deployment to S3.

### Type Checking

Run TypeScript type checking:
```bash
npx tsc --noEmit
```

## Usage Flow

1. **Upload Video**: 
   - Drag and drop a video file or click to browse
   - Supported formats: MP4, MOV, AVI (max 5GB)
   - Watch upload progress in real-time

2. **Start Analysis**: 
   - Enter an analysis dimension (e.g., "Extract all goal-scoring segments")
   - Use example chips for quick selection
   - Click "Start Analysis" to begin processing

3. **Monitor Progress**: 
   - View real-time status for all stages:
     - Upload (completed)
     - Analysis (AI processing)
     - Extraction (segment extraction)
     - Synthesis (video concatenation)
   - Progress bars show percentage completion

4. **View Result**: 
   - Play the synthesized video once processing is complete
   - Use Video.js controls (play, pause, seek, volume)
   - View video metadata (duration)

5. **Process Another**: 
   - Click "Process Another Video" to start a new job

## Components

### VideoUploader
Handles file selection, validation, and upload to S3 using presigned URLs.

**Features:**
- Drag-and-drop support
- File type and size validation
- Direct S3 upload with XMLHttpRequest
- Real-time upload progress (0-100%)
- Success/error status messages

### AnalysisForm
Captures user's analysis dimension input and triggers the video analysis process.

**Features:**
- Text area for custom analysis dimensions
- Example chips for quick selection
- Form validation
- Loading state during API call
- Success/error feedback

### ProgressTracker
Polls the backend for job status and displays real-time progress.

**Features:**
- Status display for all operations (upload, analysis, extraction, synthesis)
- Progress bars for extraction and synthesis
- Automatic polling every 2 seconds
- Error message display
- Segment count information

### VideoPlayer
Integrates Video.js to display the synthesized video with full playback controls.

**Features:**
- Video.js player with standard controls
- Play, pause, seek, volume adjustment
- Playback speed control (0.5x, 1x, 1.5x, 2x)
- Video metadata display (duration)
- Error handling for loading failures

### ErrorBoundary
Catches and handles React component errors gracefully.

**Features:**
- Prevents entire application crash
- User-friendly error display
- Reload button to recover

## State Management

The application uses React Context API (`JobContext`) for global state:

```typescript
interface JobState {
  videoId: string | null;
  fileName: string | null;
  isAnalyzing: boolean;
  synthesizedVideoUrl: string | null;
}
```

**Actions:**
- `setVideoId(videoId, fileName)` - Set current video
- `startAnalysis()` - Mark analysis as started
- `setVideoComplete(videoUrl)` - Set synthesized video URL
- `resetJob()` - Reset to initial state

## API Integration

The `api.ts` service handles all backend communications with retry logic:

### Endpoints

- **POST /upload/initiate** - Get presigned URL for upload
- **POST /analyze** - Trigger video analysis
- **GET /status/{videoId}** - Get job status

### Features

- Automatic retry with exponential backoff (max 3 attempts)
- 30-second timeout for API calls
- XMLHttpRequest for S3 upload with progress tracking
- Error handling and user-friendly messages

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `REACT_APP_API_ENDPOINT` | Backend API Gateway URL | Required |
| `REACT_APP_AWS_REGION` | AWS region | us-east-1 |
| `REACT_APP_MAX_VIDEO_SIZE_GB` | Max video size in GB | 5 |
| `REACT_APP_STATUS_POLLING_INTERVAL_MS` | Polling interval in ms | 2000 |
| `REACT_APP_SUPPORTED_VIDEO_FORMATS` | Supported MIME types | video/mp4,video/quicktime,video/x-msvideo |

## Styling

The application uses CSS Modules for component-specific styling:

- **Responsive Design**: Optimized for desktop (768px+)
- **Color Scheme**: Modern gradient header with clean white cards
- **Animations**: Smooth transitions and loading spinners
- **Accessibility**: Focus states and keyboard navigation

## Browser Support

- Chrome (latest)
- Firefox (latest)
- Safari (latest)
- Edge (latest)

## Troubleshooting

### Upload fails
- **Check API endpoint**: Verify `.env` has correct API Gateway URL
- **Check backend**: Ensure Lambda functions are deployed and running
- **Check file**: Verify file is under 5GB and in supported format (MP4, MOV, AVI)
- **Check CORS**: Ensure API Gateway has CORS enabled for your origin

### Video won't play
- **Check console**: Look for errors in browser developer console
- **Check URL**: Verify synthesized video URL is valid and accessible
- **Check Video.js**: Ensure Video.js library loaded correctly
- **Check format**: Verify video is in MP4 format

### Status not updating
- **Check network**: Look for failed API requests in network tab
- **Check polling**: Verify `REACT_APP_STATUS_POLLING_INTERVAL_MS` is set
- **Check backend**: Ensure Status Lambda is returning correct data
- **Check DynamoDB**: Verify job status is being updated in database

### TypeScript errors
- **Run type check**: `npx tsc --noEmit`
- **Check imports**: Verify all imports are correct
- **Check types**: Ensure type definitions match API responses

## Deployment

The frontend is automatically deployed to S3 and served via CloudFront by the CDK stack. See the main project README for deployment instructions.

## License

See the main project LICENSE file.
