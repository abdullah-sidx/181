# Research sources

Accessed 20 December 2026. These are method references. No external source code was copied.

The coding workflow recommendation uses Google's [Gemini Helium in Google Antigravity](https://antigravity.google/blog/gemini-helium-in-google-antigravity/). Vendor benchmarks are separate from FIRELINE evaluations.

## Spread physics and satellite evaluation

- Rothermel, [A mathematical model for predicting fire spread in wildland fuels](https://research.fs.usda.gov/download/treesearch/32533.pdf). Surface spread model and moisture response.
- Andrews, [The Rothermel surface fire spread model and associated developments](https://research.fs.usda.gov/download/treesearch/55928.pdf). Moisture polynomial and fuel-dependent wind and slope coefficients.
- Anderson, [Aids to determining fuel models for estimating fire behavior](https://research.fs.usda.gov/download/treesearch/6447.pdf#page=8). Grass group rate table for the grid ceiling check.
- Anderson, [Predicting wind-driven wild land fire size and shape](https://www.frames.gov/documents/behaveplus/publications/Anderson_1983_INT-RP-305.pdf). Original shape analysis.
- Finney, [FARSITE, Fire Area Simulator model development and evaluation](https://research.fs.usda.gov/download/treesearch/4617.pdf). Wind and slope, modified ellipse.
- ELMFIRE, [Mathematical background](https://www.elmfire.io/tech_ref.html). Capped axis ratio and effective midflame wind units.
- Alexandridis et al., [A cellular automata model for forest fire spread prediction](https://www.sciencedirect.com/science/article/abs/pii/S0096300308004943). Grid propagation precedent.
- Huot et al., [Next Day Wildfire Spread](https://arxiv.org/pdf/2112.02447). [Source data](https://www.kaggle.com/fantineh/next-day-wildfire-spread) and [Zarr conversion by TheRootOf3](https://huggingface.co/datasets/TheRootOf3/next-day-wildfire-spread) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes in [subset notes](OBSERVATIONS.md).
- Google Earth Engine, [GRIDMET](https://developers.google.com/earth-engine/datasets/catalog/IDAHO_EPSCOR_GRIDMET). Weather band metadata.

## Allocation and evaluation

- [Designing Seasonal Initial Attack Resource Deployment and Dispatch Rules Using a Two-Stage Stochastic Programming Procedure](https://academic.oup.com/forestscience/article-abstract/61/6/1021/4583903). Planning under scenario uncertainty.
- [Modelling and optimisation of extinction actions for wildfire suppression](https://www.repository.cam.ac.uk/items/fffa7910-9158-449d-8a45-f73777296ea2). Tree search with firefighting actions.
- [Hierarchical Framework for Optimizing Wildfire Surveillance and Suppression using Human-Autonomous Teaming](https://arxiv.org/abs/2406.17189). Learned coordination alternative.
- Google OR-Tools, [Vehicle routing](https://developers.google.com/optimization/routing/). Route and capacity constraints.
- National Weather Service, [Glossary of forecast verification metrics](https://www.weather.gov/media/owp/oh/rfcdev/docs/Glossary_Forecast_Verification_Metrics.pdf). Probabilistic evaluation.
- [Optimal Control of Conditional Value-at-Risk](https://arxiv.org/pdf/1512.05015). Tail quantities and control.
- OpenAI, [Why we no longer evaluate SWE-bench Verified](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/). Limits of test-based assessment. No contest scoring details inferred.

## Adaption

- [AutoScientist overview](https://docs.adaptionlabs.ai/autoscientist/overview/) and [Automating the Science of Model Training](https://adaptionlabs.ai/blog/autoscientist).
- [MCP tool and estimate support](https://docs.adaptionlabs.ai/tools/mcp/) and [adaptive dataset estimates](https://docs.adaptionlabs.ai/api/python/resources/datasets/methods/adapt).
- [Dataset evaluation results](https://docs.adaptionlabs.ai/api/resources/datasets/methods/get_evaluation) and [custom rubric evaluation](https://docs.adaptionlabs.ai/api/resources/datasets/subresources/custom_evals/methods/create).
- [Synthetic Data Generation Without Seed Data](https://adaptionlabs.ai/blog/measuring-dataset-generation-abilities-with-zero-seed-data) and [Invent a Dataset](https://adaptionlabs.ai/invent-a-dataset).
- Adaption [documentation index](https://docs.adaptionlabs.ai/llms.txt), [app walkthrough](https://docs.adaptionlabs.ai/runbooks/autoscientist-app-walkthrough/) and [training example](https://docs.adaptionlabs.ai/runbooks/train-with-autoscientist/).

## Participant materials

Received locally and inspected December 22, 2026. The organizer [bonus release](problem/bonus_blackout.pdf) and PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip supplied the benchmark and operating rules. No public download URL was provided. The [inventory](../results/data_quality_report.json) records provenance. The revised development, submission and panel deadlines come from the organizer announcement forwarded by the participant.
