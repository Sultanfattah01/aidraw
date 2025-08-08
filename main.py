from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import openai
import os
import json
import math
import re
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

openai.api_key = os.getenv("OPENAI_API_KEY")

class DrawingContext:
    """Dynamic context that adapts based on the prompt"""
    
    def __init__(self, canvas_width=900, canvas_height=700):
        self.canvas_width = canvas_width
        self.canvas_height = canvas_height
        self.center_x = canvas_width // 2
        self.center_y = canvas_height // 2
        
    def analyze_prompt(self, prompt: str) -> Dict[str, Any]:
        """Dynamically analyze prompt to determine drawing requirements"""
        prompt_lower = prompt.lower()
        
        context = {
            "drawing_type": "general",
            "requires_precision": False,
            "mathematical": False,
            "coordinate_system": False,
            "labels_needed": False,
            "geometric_shapes": [],
            "measurements": False,
            "angles": False,
            "suggested_scale": 1.0,
            "color_scheme": "default"
        }
        
        # Mathematical indicators
        math_indicators = [
            'circle', 'triangle', 'polygon', 'angle', 'degree', 'radian', 
            'coordinate', 'axis', 'function', 'graph', 'plot', 'unit',
            'geometry', 'trigonometry', 'sine', 'cosine', 'tangent'
        ]
        
        # Precision indicators
        precision_indicators = [
            'accurate', 'precise', 'exact', 'labeled', 'measured', 'scaled',
            'degrees', 'marked', 'numbered', 'calibrated'
        ]
        
        # Shape detection
        shapes = {
            'circle': r'\b(circle|circular)\b',
            'triangle': r'\b(triangle|triangular)\b',
            'square': r'\b(square|rectangular|rectangle)\b',
            'polygon': r'\b(polygon|hexagon|pentagon|octagon)\b',
            'line': r'\b(line|linear)\b',
            'curve': r'\b(curve|curved|arc)\b'
        }
        
        # Analyze content
        if any(indicator in prompt_lower for indicator in math_indicators):
            context["mathematical"] = True
            context["requires_precision"] = True
            
        if any(indicator in prompt_lower for indicator in precision_indicators):
            context["requires_precision"] = True
            
        if 'label' in prompt_lower or 'mark' in prompt_lower or 'degree' in prompt_lower:
            context["labels_needed"] = True
            
        if 'coordinate' in prompt_lower or 'axis' in prompt_lower or 'grid' in prompt_lower:
            context["coordinate_system"] = True
            
        if 'angle' in prompt_lower or 'degree' in prompt_lower or 'radian' in prompt_lower:
            context["angles"] = True
            
        # find shapes
        for shape, pattern in shapes.items():
            if re.search(pattern, prompt_lower):
                context["geometric_shapes"].append(shape)
                
        #  drawing type
        if context["mathematical"] and context["requires_precision"]:
            context["drawing_type"] = "mathematical_precise"
        elif context["mathematical"]:
            context["drawing_type"] = "mathematical_general"
        elif any(context["geometric_shapes"]):
            context["drawing_type"] = "geometric"
            
        return context

    def generate_dynamic_system_prompt(self, context: Dict[str, Any]) -> str:
        """Generate system prompt based on analyzed context"""
        
        base_functions = """
Available drawing functions:
- drawLine(from, to, color, thickness) - from and to are [x, y] coordinates
- drawCircle(center, radius, color, thickness, fill) - center is [x, y], fill is boolean
- drawArc(center, radius, startAngle, endAngle, color, thickness) - angles in radians
- drawRectangle(topLeft, width, height, color, thickness, fill) - topLeft is [x, y]
- drawText(text, position, color, fontSize, font, align, baseline) - position is [x, y]
- drawPolygon(points, color, thickness, fill) - points is array of [x, y] coordinates
- drawArrow(from, to, color, thickness, headSize) - draws arrow from point to point
- drawPoint(position, color, size) - draws a point/dot
- drawEllipse(center, radiusX, radiusY, color, thickness, fill) - center is [x, y]
"""
        
        canvas_info = f"""
Canvas specifications:
- Size: {self.canvas_width}x{self.canvas_height} pixels
- Center: [{self.center_x}, {self.center_y}]
- Coordinate system: (0,0) at top-left, positive Y goes down
"""
        
        # instructions context
        instructions = []
        
        if context["mathematical"]:
            instructions.append("""
Mathematical Drawing Guidelines:
- Use precise calculations for positioning
- Maintain mathematical accuracy and proportions
- For circles: use appropriate radius (100-250 pixels depending on detail needed)
- For angles: convert degrees to radians (radians = degrees * π / 180)
- Position elements to avoid overlapping unless intentional
""")
        
        if context["coordinate_system"]:
            instructions.append("""
Coordinate System Guidelines:
- Draw axes with arrows indicating positive directions
- Add tick marks and numerical labels
- Mark origin point clearly
- Use consistent scaling
""")
            
        if context["labels_needed"]:
            instructions.append("""
Labeling Guidelines:
- Position text labels clearly without overlapping shapes
- Use appropriate font sizes (12-18px for labels, 10-14px for small annotations)
- For circular arrangements: position labels radially outside the shape
- Calculate label positions mathematically for precision
""")
            
        if context["angles"]:
            instructions.append("""
Angle Guidelines:
- For degree markings: 0° = positive X axis (right), 90° = negative Y axis (up), 180° = negative X axis (left), 270° = positive Y axis (down)
- Use trigonometric functions: x = centerX + radius * cos(angle), y = centerY - radius * sin(angle) [note: subtract for canvas coordinates]
- Mark common angles: 0°, 30°, 45°, 60°, 90°, 120°, 135°, 150°, 180°, 210°, 225°, 240°, 270°, 300°, 315°, 330°
""")
            
        if context["requires_precision"]:
            instructions.append("""
Precision Requirements:
- Calculate all positions mathematically rather than estimating
- Use consistent spacing and proportions
- Ensure symmetry where appropriate
- Validate that elements don't extend beyond canvas boundaries
""")
            
        color_scheme = """
Dynamic Color Guidelines:
- Primary elements: #000000 (black)
- Secondary/guide elements: #666666 (gray)
- Highlights/important points: #ff0000 (red)
- Labels: #000000 (black)
- Background/grid: #cccccc (light gray)
- Use color meaningfully to distinguish element types
"""

        response_format = """
CRITICAL: Respond with ONLY a valid JSON array of drawing commands. No explanations, markdown, or extra text.

Format: [{"type": "functionName", "params": [param1, param2, ...]}]

Example: [{"type": "circle", "params": [[450, 350], 100, "#000000", 2, false]}]
"""
        
        
        full_prompt = f"""You are an AI that converts text descriptions into precise drawing commands for a dynamic canvas system.

{base_functions}
{canvas_info}
{''.join(instructions)}
{color_scheme}
{response_format}"""
        
        return full_prompt

class DynamicDrawingGenerator:
    def __init__(self):
        self.context_analyzer = DrawingContext()
        
    async def generate_drawing(self, prompt: str, api_key: str) -> Dict[str, Any]:
        """Generate drawing commands dynamically based on prompt analysis"""
        
        # Analyze the prompt 
        context = self.context_analyzer.analyze_prompt(prompt)
        
        # Generation
        system_prompt = self.context_analyzer.generate_dynamic_system_prompt(context)
        
        
        enhanced_prompt = self.enhance_user_prompt(prompt, context)
        
        try:
            
            response = await openai.ChatCompletion.acreate(
                model="o3-mini", 
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": enhanced_prompt}
                ],
                max_tokens=3000,  
                temperature=0.1,  
                top_p=0.9
            )
            
            commands = self.parse_and_validate_response(response.choices[0].message.content)
            
            return {
                "success": True,
                "commands": commands,
                "context": context,
                "enhanced_prompt": enhanced_prompt,
                "drawing_type": context["drawing_type"]
            }
            
        except Exception as e:
           
            return {
                "success": False,
                "error": str(e),
                "context": context,
                "suggestions": self.get_error_suggestions(context, str(e))
            }
    
    def enhance_user_prompt(self, prompt: str, context: Dict[str, Any]) -> str:
        """Dynamically enhance user prompt based on context"""
        
        enhancements = []
        
        if context["mathematical"] and "unit circle" in prompt.lower():
            enhancements.append("Include major degree markings (every 30° or 45°)")
            enhancements.append("Add coordinate axes through the center")
            enhancements.append("Label key angles clearly")
            
        if context["coordinate_system"]:
            enhancements.append("Include numbered tick marks on axes")
            enhancements.append("Add axis labels (x, y)")
            enhancements.append("Mark the origin point")
            
        if context["geometric_shapes"] and context["labels_needed"]:
            enhancements.append("Label all vertices, angles, and significant points")
            enhancements.append("Use clear, non-overlapping text positioning")
            
        if context["requires_precision"]:
            enhancements.append("Use mathematical precision for all measurements and angles")
            enhancements.append("Ensure proper scaling and proportions")
            
        if enhancements:
            enhanced = f"{prompt}. Additionally: {'; '.join(enhancements)}"
        else:
            enhanced = prompt
            
        return enhanced
    
    def parse_and_validate_response(self, response_text: str) -> List[Dict[str, Any]]:
        """Parse and validate AI response with dynamic validation"""
        
        if not response_text or not response_text.strip():
            raise ValueError("Empty response from AI")
        
        cleaned = response_text.strip()
        
       
        json_match = re.search(r'\[[\s\S]*\]', cleaned)
        if json_match:
            cleaned = json_match.group(0)
        else:
            
            object_matches = re.findall(r'\{[^}]*\}', cleaned)
            if object_matches:
                cleaned = '[' + ','.join(object_matches) + ']'
        
        # Remove markdown and formatting
        cleaned = re.sub(r'```json\n?', '', cleaned)
        cleaned = re.sub(r'```\n?', '', cleaned)
        cleaned = cleaned.strip()
        
        if not (cleaned.startswith('[') and cleaned.endswith(']')):
            raise ValueError(f"Response is not a valid JSON array: {cleaned[:100]}...")
        
        try:
            commands = json.loads(cleaned)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON structure: {e}")
        
        if not isinstance(commands, list):
            raise ValueError("Response is not an array of commands")
        
        
        valid_types = ['line', 'circle', 'arc', 'rectangle', 'text', 'polygon', 'arrow', 'point', 'ellipse']
        
        for i, command in enumerate(commands):
            if not isinstance(command, dict):
                raise ValueError(f"Command {i} is not an object")
                
            if 'type' not in command:
                raise ValueError(f"Command {i} missing 'type' field")
                
            if 'params' not in command:
                raise ValueError(f"Command {i} missing 'params' field")
                
            if command['type'] not in valid_types:
                raise ValueError(f"Command {i} has invalid type: {command['type']}")
                
            if not isinstance(command['params'], list):
                raise ValueError(f"Command {i} params must be an array")
        
        return commands
    
    def get_error_suggestions(self, context: Dict[str, Any], error: str) -> List[str]:
        """Provide dynamic suggestions based on context and error"""
        suggestions = []
        
        if "JSON" in error:
            suggestions.append("Try rephrasing your request more simply")
            suggestions.append("Break complex drawings into smaller parts")
            
        if context["mathematical"]:
            suggestions.append("For mathematical drawings, be specific about measurements and angles")
            suggestions.append("Specify if you need coordinate axes or grid lines")
            
        if context["requires_precision"]:
            suggestions.append("Consider using more descriptive geometric terms")
            suggestions.append("Specify desired scale or size requirements")
            
        return suggestions

generator = DynamicDrawingGenerator()

@app.post("/draw")
async def dynamic_draw_endpoint(request: Request):
    """Main dynamic drawing endpoint"""
    try:
        body = await request.json()
        prompt = body.get("prompt", "").strip()
        api_key = body.get("api_key") or os.getenv("OPENAI_API_KEY")
        
        if not prompt:
            raise HTTPException(status_code=400, detail="Prompt is required")
            
        if not api_key:
            raise HTTPException(status_code=400, detail="OpenAI API key is required")
        
        
        original_key = openai.api_key
        openai.api_key = api_key
        
        try:
            result = await generator.generate_drawing(prompt, api_key)
            return result
        finally:
            openai.api_key = original_key
            
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON in request")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Drawing generation error: {str(e)}")

@app.post("/analyze")
async def analyze_prompt_endpoint(request: Request):
    """Analyze a prompt to show what the system detected"""
    try:
        body = await request.json()
        prompt = body.get("prompt", "").strip()
        
        if not prompt:
            raise HTTPException(status_code=400, detail="Prompt is required")
        
        context = generator.context_analyzer.analyze_prompt(prompt)
        enhanced_prompt = generator.enhance_user_prompt(prompt, context)
        system_prompt = generator.context_analyzer.generate_dynamic_system_prompt(context)
        
        return {
            "original_prompt": prompt,
            "enhanced_prompt": enhanced_prompt,
            "detected_context": context,
            "system_prompt_length": len(system_prompt),
            "recommendations": generator.get_error_suggestions(context, "")
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis error: {str(e)}")

@app.get("/health")
async def health_check():
    return {
        "status": "healthy", 
        "service": "Dynamic AI Drawing API",
        "features": [
            "Dynamic prompt analysis",
            "Context-aware system prompts", 
            "Mathematical precision support",
            "Automatic prompt enhancement",
            "Flexible validation"
        ]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)