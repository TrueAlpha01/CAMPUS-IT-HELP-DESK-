# Campus IT Helpdesk Assistant
## Design, Implementation and Evaluation Report

**Technology:** Rasa Open Source 3.6.21  
**Programming language:** Python 3.10  
**Project type:** Conversational AI support assistant

## Abstract

This project presents the design, implementation and evaluation of a Campus IT Helpdesk Assistant developed using the Rasa conversational AI framework. The system is intended to help university students and staff troubleshoot common information technology problems without initially requiring direct assistance from IT personnel. Its scope covers three service areas: campus Wi-Fi connectivity, Learning Management System (LMS) access and classroom audio-visual (AV) equipment.

The assistant combines natural language understanding, dialogue management, a locally stored troubleshooting knowledge base and custom Python actions. Users can describe problems in natural language, receive relevant troubleshooting guidance, complete instructions step by step and confirm whether an issue has been resolved. Additional functions include clarification, correction, feedback, safe fallback and simulated support-ticket creation.

The knowledge base contains 32 structured troubleshooting records. The NLU model defines 22 intents and three entities representing service, device and error type. Evaluation included unit testing, held-out NLU testing, dialogue-policy testing and a latency benchmark. The recorded results were 14 passing unit tests, 22 correctly predicted dialogue test stories and 25 successful latency requests. Held-out intent accuracy was 78.79%, while entity macro F1 was 59.93%, indicating that entity extraction requires further improvement.

Three simulated expert-persona walkthroughs were also designed to examine Wi-Fi, LMS and AV scenarios. These are explicitly treated as scenario-based evaluations rather than real participant studies. The project demonstrates a practical conversational support prototype while recognising limitations relating to NLU performance, simulated ticketing and the absence of integration with a live university IT infrastructure.

## 1. Introduction

Universities depend on digital services for teaching, learning, communication and administration. Students and staff regularly use wireless networks, online learning platforms and classroom presentation equipment. When these services fail, users may experience interruptions to coursework, lectures and other academic activities.

Traditional IT support commonly relies on helpdesk portals, email, telephone calls or direct communication with technical staff. Although these channels remain important, users may have difficulty identifying the correct support category or describing a technical problem. Support teams may also receive repeated requests involving common issues that could initially be addressed through clear troubleshooting guidance.

Conversational artificial intelligence offers a potential way to make initial technical support more accessible. A conversational assistant allows users to describe problems using ordinary language rather than navigating complex forms or searching through technical documentation. Natural language understanding can identify the likely intent and relevant information, while dialogue management determines the next appropriate response.

The Campus IT Helpdesk Assistant was developed to explore this approach in a university context. It focuses on three recurring categories of support: Wi-Fi connectivity, LMS access and AV equipment. The system provides a local knowledge base and guides users through troubleshooting instructions. It also supports clarification when information is insufficient and provides a route towards human support when automated guidance is unsuitable.

The project is an academic prototype rather than a production university helpdesk. Its support-ticket function is simulated: records are stored locally and are not transmitted to actual IT personnel. This distinction is important when evaluating the system because a successful simulated interaction does not establish integration with an operational support organisation.

## 2. Aim and Objectives

The main aim was to design and implement a conversational assistant capable of providing structured initial support for common campus IT problems.

The objectives were:

1. Develop a Rasa-based conversational system supporting Wi-Fi, LMS and AV troubleshooting.
2. Create a structured local knowledge base containing at least 30 troubleshooting records.
3. Implement at least 10 intents and extract service, device and error-type information.
4. Provide context-aware, step-by-step troubleshooting and resolution confirmation.
5. Support clarification, correction, feedback, fallback and human-support guidance.
6. Implement privacy-conscious simulated ticket creation with explicit user consent.
7. Evaluate NLU performance using held-out examples and appropriate classification metrics.
8. Test custom actions and dialogue behaviour and measure response latency.
9. Document limitations, ethical considerations and possible future improvements.

## 3. Scope

The assistant addresses initial troubleshooting rather than comprehensive technical diagnosis. Its knowledge base covers common problems associated with campus connectivity, learning platforms and classroom AV equipment. The system can guide users through predefined procedures and record attempted steps in a simulated ticket.

The project does not connect to university authentication systems, network infrastructure, LMS administration interfaces or real ticket-management software. It does not verify whether a university service is operational. The included guidance is illustrative and should be checked against official institutional documentation before deployment.

The application is designed to run locally using a Rasa server, a custom action server and a browser-based frontend. This architecture supports development and demonstration without requiring a cloud-hosted conversational service.


## 4. Background and Technology

Conversational assistants provide a natural-language interface through which users can describe problems and receive relevant guidance. In a campus IT environment, this can make initial support more accessible than searching through separate help pages. However, a useful helpdesk assistant must do more than match a question to a fixed answer. It should identify the type of service involved, gather relevant context, guide the user through troubleshooting and respond appropriately when the problem remains unresolved.

This project uses Rasa Open Source as its conversational framework. Rasa separates natural-language understanding from dialogue management. Natural-language understanding processes a message and predicts an intent, while dialogue management selects the next response or action based on the conversation context. This separation makes the system easier to extend and test than a collection of unrelated keyword-based responses.

The NLU pipeline uses a DIETClassifier to learn intent and entity predictions from labelled examples. Intents represent the user's communicative goal, such as reporting a Wi-Fi problem, asking for help or confirming that an issue is resolved. Entities represent useful information extracted from the message. The project uses service, device and error_type entities to capture the affected campus service, the user's device and the reported problem category. Entity extraction can reduce the need for repeated questions, although predictions may be incomplete or incorrect and should not be treated as certain facts.

Dialogue policies use the current conversation state and learned dialogue patterns to predict the next action. The project combines learned dialogue behaviour with rules for important transitions, including troubleshooting progress, resolution confirmation and ticket consent. Rules are particularly useful where the assistant must follow a predictable sequence or avoid taking an action without explicit permission. A fallback mechanism provides a safer response when the system is uncertain rather than pretending to understand every message.

Rasa custom actions provide functionality beyond static text responses. In this project, custom Python actions search a local JSON knowledge base, return troubleshooting guidance, track progress through sequential steps and create simulated support-ticket records. The local knowledge base contains 32 records covering Wi-Fi, learning-management-system and audio-visual issues. Each record includes descriptive metadata and a sequence of troubleshooting steps. Keeping this information in a separate file allows guidance to be reviewed or updated without redesigning the dialogue model.

The application has three main runtime components: the browser frontend, the Rasa server and the custom action server. The frontend sends messages to the Rasa REST webhook. Rasa interprets the message and manages the dialogue, calling the action server when a custom operation is required. The action server reads local project data and returns its result to Rasa, which sends the response back to the frontend. The application can therefore be demonstrated locally without depending on an external hosted conversational service.

Python is used for custom actions, data handling and tests. YAML files define the domain, NLU examples, rules and stories, while JSON stores the knowledge-base records and simulated tickets. This combination keeps conversational configuration, support content and application logic in separate, maintainable files.

## 5. Requirements and System Architecture

### 5.1 Functional Requirements

The system was designed around the practical needs of students and teaching staff who encounter routine campus technology problems. The main functional requirements were:

- Identify whether a reported problem concerns Wi-Fi, the learning management system or classroom audio-visual equipment.
- Recognise relevant information, including the affected service, device and error category.
- Retrieve a suitable troubleshooting article from a local knowledge base.
- Present instructions in an ordered sequence rather than overwhelming the user with a long list of possible solutions.
- Allow users to provide additional information, correct earlier details and report whether a suggested step worked.
- Offer human-support guidance when automated troubleshooting is insufficient.
- Create a simulated support record only when the user explicitly requests or accepts ticket creation.
- Provide a fallback response when the assistant cannot confidently interpret a message.

These requirements were translated into Rasa intents, entities, slots, response templates, dialogue rules and custom actions.

### 5.2 Non-functional Requirements

The prototype also needed to be understandable, reproducible and safe to demonstrate. It was therefore designed to operate locally without depending on a live university support platform. Troubleshooting instructions use straightforward language and are delivered one step at a time. The application avoids requesting passwords, authentication codes or other sensitive credentials.

Reliability was considered through separate tests for custom action behaviour, dialogue predictions and NLU classification. Maintainability was supported by keeping troubleshooting information in a structured JSON file rather than embedding every article directly in the action code. This makes it possible to update individual records without redesigning the conversation system.

### 5.3 Architecture

The application consists of three principal components: a browser-based frontend, the Rasa conversational server and a custom action server. The frontend sends user messages to the Rasa REST webhook. Rasa interprets the message, manages the dialogue state and selects an appropriate response or action. When external processing is needed, Rasa communicates with the custom action server, which searches the local knowledge base or performs the requested ticket operation.

The knowledge base and simulated ticket records are stored locally as JSON files. This arrangement separates conversational logic from support content and ticket storage.

```mermaid
flowchart TD
    A[Student or Staff Member] --> B[Browser Frontend]
    B --> C[Rasa REST Webhook]
    C --> D[NLU and Dialogue Management]
    D --> E[Response Templates]
    D --> F[Custom Action Server]
    F --> G[Local Knowledge Base]
    F --> H[Simulated Ticket Store]
    E --> B
    F --> C
```

### 5.4 Component Responsibilities

The frontend provides the conversation interface and displays the assistant's responses. The Rasa server handles intent recognition, entity extraction, slot management and dialogue decisions. The action server contains application-specific Python logic, including knowledge-base retrieval, sequential troubleshooting and consent-based simulated ticket creation.

This separation also supports independent testing. NLU performance can be assessed using held-out messages, custom actions can be tested with unit tests, and dialogue behaviour can be examined through conversation stories. The architecture is suitable for a local academic prototype, although a real institutional deployment would require stronger security controls, operational monitoring and approved integrations.

## 6. Implementation Details

### 6.1 Intent and Entity Design

The conversational domain defines 22 intent labels, including the fallback intent. The ordinary NLU training data contains 21 trained intents, while the fallback intent is handled as a system-level response for messages that cannot be confidently classified. The trained categories cover greetings, help requests, Wi-Fi problems, LMS problems, AV problems, clarification, correction, feedback, troubleshooting progress, resolution status, human support and ticket-related requests.

The training dataset contains 342 examples, with at least 12 examples for each trained intent. Examples were written to represent different ways a student or staff member might express the same need. This variation is important because users do not necessarily describe a technical problem using the terminology expected by a support team.

Three entity types are used: service, device and error_type. The service entity identifies the affected campus facility or platform. The device entity captures the equipment involved, such as a laptop or smartphone. The error_type entity represents the reported symptom or category of failure. These values help the dialogue system retain relevant context and select more appropriate troubleshooting guidance. Entity extraction is not assumed to be perfect, so the assistant can request clarification when information is missing.

### 6.2 Knowledge Base

Troubleshooting content is stored in data/knowledge_base.json. The file contains 32 records: 10 Wi-Fi records, 11 LMS records and 11 AV records. Each record has a unique identifier, title, category, relevant device information, error type, keywords, troubleshooting steps, source information and review metadata.

The custom search action uses the user's reported problem and available context to find a relevant record. Once a suitable article is identified, its steps are made available to the dialogue system. Separating the articles from Python code makes the support content easier to maintain and allows individual procedures to be updated without changing the conversational model.

### 6.3 Sequential Troubleshooting

The assistant does not simply return every possible solution at once. It maintains troubleshooting context through conversation slots, including the selected service, device, error category, retrieved steps and current step index. The next-step action provides the appropriate instruction and records progress. The user can indicate whether a step has been completed and whether the original issue is resolved.

If the issue remains unresolved, the dialogue can continue to another available step or guide the user towards human assistance. This approach gives the conversation a clear progression and helps avoid repeatedly presenting the same initial advice. Clarification and correction intents also allow the user to amend information when the assistant has misunderstood the problem.

### 6.4 Custom Actions and Ticket Handling

The project implements custom actions in actions/actions.py. The knowledge-base search action retrieves relevant guidance, while the next-step action manages the ordered troubleshooting procedure. A separate ticket action handles simulated escalation.

Ticket creation requires an explicit request or user consent. The action generates a reference beginning with CIT-, records the issue and attempted troubleshooting information, and stores the record in data/support_tickets.json. Sensitive text is redacted before storage. The record is labelled as simulated and not sent to IT staff. This distinction is important because the prototype has no connection to a real institutional ticketing platform.

### 6.5 Dialogue Configuration and Frontend

The Rasa domain defines intents, entities, slots, responses and custom actions. NLU examples are maintained in data/nlu.yml, while rules and stories describe expected dialogue behaviour. Rules control important transitions such as resolution confirmation and consent-based ticket creation. Stories provide examples of longer conversational paths.

The browser frontend communicates with the Rasa REST endpoint, while the action server runs separately to process custom operations. The application is configured for local demonstration, allowing the conversational workflow to be tested without publishing student support information to an external service.

## 7. Representative Dialogue Scenarios

The following scenarios illustrate how the assistant is intended to handle three common campus support situations. They are representative examples of the system's conversational design rather than transcripts of interviews or independently observed user sessions.

### 7.1 Campus Wi-Fi Connectivity

A student reports that a laptop cannot connect to the campus wireless network. The assistant identifies the Wi-Fi service and asks for the device or relevant error information if these details are not available. It then searches the local knowledge base and presents the first relevant troubleshooting instruction. The student confirms completion, allowing the assistant to provide the next step where necessary.

After attempting the suggested actions, the student is asked whether connectivity has been restored. If the issue is resolved, the conversation can conclude with confirmation. If it remains unresolved, the assistant can offer further guidance or human-support escalation. This scenario demonstrates service identification, device context, sequential instructions and resolution confirmation.

### 7.2 Learning Platform Access

A postgraduate student reports difficulty accessing course material through the learning management system. The assistant identifies the LMS-related request and gathers missing information, such as the device or the type of error displayed. It uses the available context to search for a relevant knowledge-base record.

The assistant presents troubleshooting guidance one step at a time and allows the student to correct inaccurate information. The conversation then checks whether access has been restored. If the available procedures do not resolve the problem, the student can be directed towards institutional support. The scenario demonstrates clarification, correction and context-aware retrieval.

### 7.3 Classroom Audio-Visual Problem

A lecturer reports that classroom projection or audio equipment is not working. The assistant identifies the AV service and asks for relevant details about the equipment and symptom. It retrieves an applicable procedure and provides manageable troubleshooting instructions.

If the problem continues, the assistant explains that further support may be needed. A simulated support record can be created only following an explicit request or acceptance. The generated reference helps identify the local record, but it does not represent a real service request sent to university IT staff. This scenario illustrates escalation, user consent and transparent communication about system limitations.

These scenarios cover the three principal service categories and demonstrate how the same dialogue structure can support different technical contexts without treating every problem as an identical troubleshooting request.

## 8. Testing and Evaluation

Testing was conducted at several levels to examine whether the prototype behaves as intended. The evaluation covered custom action unit tests, dialogue story predictions, held-out NLU classification and response latency. These tests provide different forms of evidence and should not be treated as interchangeable measures of overall system quality.

### 8.1 Custom Action Unit Tests

The custom action test suite was executed using pytest. All 14 tests passed. These tests examine the implemented action behaviour independently, providing checks for application-specific processing such as knowledge-base operations and ticket handling. Passing unit tests indicates that the tested cases behaved as expected, but it does not establish that every possible real-world support problem can be handled correctly.

### 8.2 Dialogue Story Testing

Rasa Core testing was performed using 22 test stories. All 22 stories passed at the conversation level. The action-level results reported 63 correct predictions out of 63, giving an action prediction accuracy of 100%. The test output also reported no failed stories and no story warnings.

These results indicate that the trained dialogue policies predicted the expected action sequences for the supplied test conversations. However, Rasa Core story testing evaluates dialogue predictions and does not execute custom actions as a live end-to-end integration test. The unit tests therefore provide separate evidence about custom action behaviour. A further integration test that exercises the running Rasa server, action server and persistent ticket storage together would provide stronger evidence of complete runtime behaviour.

### 8.3 Held-out NLU Evaluation

The NLU model was evaluated using a separate test dataset containing 66 examples across 22 intent labels. The measured intent accuracy was 78.79%. Macro precision was 79.39%, macro recall was 78.79% and macro F1 was 75.53%.

The macro F1 result is particularly useful because it gives equal importance to the evaluated intent classes rather than allowing more frequent classes to dominate the aggregate score. The results show that the model can recognise many of the supplied requests, but classification errors remain. The confusion matrix provides a way to identify which intent categories are being confused and where additional or more varied training examples may be useful.

Entity evaluation produced a token-level accuracy of 96.03%, macro precision of 47.41%, macro recall of 83.33% and macro F1 of 59.93%. The difference between token accuracy and entity F1 is important: a high token-level accuracy does not necessarily mean that complete entity spans are consistently identified. Entity extraction therefore remains an area for improvement, particularly where accurate device or error information affects troubleshooting retrieval.

### 8.4 Response Latency

A benchmark of 25 requests was conducted against the running local Rasa server. All 25 requests completed successfully. The measured median latency was 67.26 milliseconds, the mean was 102.69 milliseconds and the 95th-percentile latency was 88.20 milliseconds. The minimum recorded latency was 48.22 milliseconds and the maximum was 967.59 milliseconds.

The maximum was substantially higher than the median, reflecting a slower request in the measured sample. The first-request warm-up effect was retained in the results rather than excluded to make performance appear better. These measurements describe the tested local environment and should not be interpreted as guaranteed response times under production traffic or on different hardware.

### 8.5 Overall Interpretation

The evaluation demonstrates that the prototype's tested dialogue paths and custom action unit tests passed, while the held-out NLU results show scope for further improvement. In particular, entity macro F1 is lower than intent macro F1, suggesting that entity extraction deserves additional attention. The latency measurements indicate that the local application responded quickly for most benchmark requests, although the small sample and single-machine setup limit generalisation.

Taken together, the results support the feasibility of the prototype for an academic demonstration. They do not establish production readiness, institutional policy compliance or reliable diagnosis of every campus IT problem.
